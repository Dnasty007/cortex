#!/usr/bin/env python3
"""Propose a Cortex layout for an existing folder.

Reads the source. Writes proposal.md in an outside directory. Does not move,
delete, pack, or edit the source.
"""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
from pathlib import Path

from pack_brain import PHONE, is_under, residue, scrub
from sequences import PROCESS_NAME, STEP_NAME


CATALOG = {
    "readme.md": ("README.md", "root entry file"),
    "agents.md": ("AGENTS.md", "soul file"),
    "claude.md": ("CLAUDE.md", "soul file"),
    "soul.md": ("SOUL.md", "soul file"),
    "gemini.md": ("AGENTS.md pointer", "root entry file"),
    "start.md": ("START.md", "open instruction"),
    "birth.md": ("BIRTH.md", "birth ritual"),
    "grow.md": ("GROW.md", "growth instructions"),
    "index.md": ("AGENTS.md pointer", "root index"),
    "_index.md": ("AGENTS.md pointer", "root index"),
}
BACKUP_SUFFIXES = {".bak", ".backup", ".old", ".orig"}
RAY = "Ray decides"


def backup_reason(name: str) -> str:
    if name.endswith("~"):
        return "the name ends with ~"
    suffix = Path(name).suffix.casefold()
    if suffix in BACKUP_SUFFIXES:
        return f"the name ends with {suffix}"
    stem = Path(name).stem.casefold()
    if stem.endswith(" copy") or stem.endswith(" - copy") or stem.endswith(" backup"):
        return "the name is an obvious backup or old copy"
    if stem.endswith("_backup") or stem.endswith("-backup") or stem.endswith("(old)"):
        return "the name is an obvious backup or old copy"
    if len(stem) >= 4 and stem.endswith(")") and " (" in stem:
        number = stem[stem.rfind(" (") + 2 : -1]
        if number.isdigit() and len(number) <= 2 and int(number) >= 1:
            return "the name is a numbered copy"
    return ""


def _visible_anchor(path: str) -> bool:
    return not any(part.startswith(".") for part in Path(path).parts)


def _mask_phones(text: str, identity: str) -> str:
    suffix = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:8]

    def replace(_match: object) -> str:
        return f"[phone]-{suffix}"

    return PHONE.sub(replace, text)


def _regular_file(path: Path) -> bool:
    try:
        return path.is_file() and not path.is_symlink()
    except OSError:
        return False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _files(root: Path) -> list[Path]:
    found: list[Path] = []
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            children = list(current.iterdir())
        except OSError:
            continue
        for child in children:
            try:
                linked = child.is_symlink()
            except OSError:
                found.append(child)
                continue
            if linked:
                found.append(child)
                continue
            try:
                is_dir = child.is_dir()
            except OSError:
                continue
            if is_dir:
                if child.name.startswith("."):
                    continue
                stack.append(child)
                continue
            found.append(child)
    return found


def _skill_destination(root: Path, path: Path) -> str:
    rel = path.relative_to(root)
    parts = rel.parts
    if len(parts) >= 3 and parts[-1] == "SKILL.md":
        return f"skills/{parts[-3]}/{parts[-2]}/SKILL.md"
    if len(parts) >= 2 and parts[-1] == "SKILL.md":
        return f"skills/general/{parts[-2]}/SKILL.md"
    parent = path.parent.name if path.parent != root else "skill"
    slug = parent if PROCESS_NAME.fullmatch(parent) else "skill"
    return f"skills/general/{slug}/SKILL.md"


def _outside(source: Path, dest: Path) -> bool:
    try:
        same = source.resolve() == dest.resolve()
        nested = is_under(source, dest) or is_under(dest, source)
    except OSError:
        return False
    return not same and not nested


def propose(source: Path) -> str:
    rows: list[dict[str, str]] = []
    clashes: dict[tuple[str, str], list[str]] = {}
    for path in _files(source):
        try:
            rel = path.relative_to(source).as_posix()
        except ValueError:
            continue
        if path.is_symlink():
            rows.append({"path": rel, "role": "unknown", "destination": RAY, "evidence": "symlink, not followed"})
            continue
        if not _regular_file(path):
            rows.append({"path": rel, "role": "unknown", "destination": RAY, "evidence": "not a regular file"})
            continue
        try:
            digest = _sha256(path)
        except OSError:
            rows.append({"path": rel, "role": "unknown", "destination": RAY, "evidence": "could not be read"})
            continue
        reason = backup_reason(path.name)
        if reason:
            rows.append({"path": rel, "role": "dead", "destination": "archive, not deleted", "evidence": reason, "sha256": ""})
            continue
        row = _classify(source, path, rel)
        row["sha256"] = digest
        rows.append(row)
    rows.sort(key=lambda item: item["path"].casefold())
    seen_hash: dict[str, str] = {}
    kept: list[dict[str, str]] = []
    for row in rows:
        digest = row.pop("sha256", "")
        if (
            row["role"] == "dead"
            or not digest
            or not _visible_anchor(row["path"])
            or row.get("evidence") == "symlink, not followed"
        ):
            kept.append(row)
            continue
        earlier = seen_hash.get(digest)
        if earlier:
            kept.append({
                "path": row["path"],
                "role": "dead",
                "destination": "archive, not deleted",
                "evidence": f"same sha256 as {earlier}",
            })
            continue
        seen_hash[digest] = row["path"]
        kept.append(row)
    rows = kept
    for row in rows:
        if row["role"] != "contract":
            continue
        parts = Path(row["path"]).parts
        if len(parts) < 3:
            continue
        match = STEP_NAME.fullmatch(parts[-2])
        if not match or not PROCESS_NAME.fullmatch(parts[-3]):
            continue
        process = parts[-3]
        clashes.setdefault((process, match.group(1)), []).append(str(Path(*parts[:-1]).as_posix()))
    for (process, order), folders in clashes.items():
        if len(folders) < 2:
            continue
        named = ", ".join(sorted(set(folders)))
        for row in rows:
            if row["role"] != "contract":
                continue
            parent = str(Path(row["path"]).parent.as_posix())
            if parent in folders:
                row["destination"] = RAY
                row["evidence"] = f"shares {order} in sequences/{process}: {named}"
    shown = []
    for row in rows:
        identity = row["path"]
        shown.append({
            "path": _mask_phones(row["path"], identity),
            "role": row["role"],
            "destination": _mask_phones(row["destination"], identity),
            "evidence": _mask_phones(row["evidence"], identity),
        })
    shown_clashes: dict[tuple[str, str], list[str]] = {}
    for key, folders in clashes.items():
        shown_clashes[key] = [_mask_phones(folder, folder) for folder in folders]
    text = _render(shown, shown_clashes)
    scrubbed, _counts = scrub(text)
    if residue(scrubbed):
        scrubbed = _counts_only(rows) + "\nThe proposal still matched a secret pattern after scrubbing, so file paths were left out.\n"
    return scrubbed


def _classify(source: Path, path: Path, rel: str) -> dict[str, str]:
    parts = Path(rel).parts
    if "output" in parts[:-1] or (path.name.casefold() == "check.md" and (STEP_NAME.fullmatch(path.parent.name) or path.parent.name == "output")):
        return {"path": rel, "role": "product", "destination": "left behind", "evidence": "a step product stays in the source"}
    if path.name == "SKILL.md":
        return {
            "path": rel,
            "role": "factory",
            "destination": _skill_destination(source, path),
            "evidence": "SKILL.md is a skill file",
        }
    if path.name.casefold() == "context.md":
        destination = RAY
        evidence = "CONTEXT.md is a step contract, and the folder is not a numbered step"
        if len(parts) >= 3 and STEP_NAME.fullmatch(parts[-2]) and PROCESS_NAME.fullmatch(parts[-3]):
            destination = f"sequences/{parts[-3]}/{parts[-2]}/CONTEXT.md"
            evidence = "CONTEXT.md is a numbered step contract"
        elif len(parts) >= 2 and STEP_NAME.fullmatch(parts[-2]):
            evidence = "CONTEXT.md is a step contract, and the process folder name is not a lowercase hyphenated word"
        return {"path": rel, "role": "contract", "destination": destination, "evidence": evidence}
    if len(parts) == 1 and path.name.casefold() in CATALOG:
        destination, kind = CATALOG[path.name.casefold()]
        return {"path": rel, "role": "catalog", "destination": destination, "evidence": kind}
    return {"path": rel, "role": "unknown", "destination": RAY, "evidence": "no placement rule matched"}


def _counts_only(rows: list[dict[str, str]]) -> str:
    counts = {role: 0 for role in ("catalog", "contract", "factory", "product", "dead", "unknown")}
    for row in rows:
        counts[row["role"]] = counts.get(row["role"], 0) + 1
    lines = ["# Restructure proposal", "", "The source was not modified.", "", "## Counts", ""]
    lines.append(f"files: {len(rows)}")
    for role in ("catalog", "contract", "factory", "product", "dead", "unknown"):
        lines.append(f"{role}: {counts[role]}")
    return "\n".join(lines)


def _render(rows: list[dict[str, str]], clashes: dict[tuple[str, str], list[str]]) -> str:
    body = _counts_only(rows)
    lines = [body, "", "## Files", ""]
    for row in sorted(rows, key=lambda item: item["path"].casefold()):
        lines.append(f"- path: {row['path']}")
        lines.append(f"  role: {row['role']}")
        lines.append(f"  destination: {row['destination']}")
        lines.append(f"  evidence: {row['evidence']}")
    lines.extend(["", "## Numbered sequences", ""])
    placed: dict[str, list[tuple[str, str]]] = {}
    for row in rows:
        if row["role"] != "contract" or not str(row["destination"]).startswith("sequences/"):
            continue
        parts = Path(row["destination"]).parts
        if len(parts) != 4:
            continue
        match = STEP_NAME.fullmatch(parts[2])
        if not match:
            continue
        placed.setdefault(parts[1], []).append((match.group(1), row["destination"]))
    if not placed and not any(len(folders) > 1 for folders in clashes.values()):
        lines.append("No numbered sequence was found.")
    for process in sorted(placed):
        lines.append(process)
        steps = sorted(placed[process], key=lambda item: (int(item[0]), item[1]))
        for order, destination in steps:
            lines.append(f"- {order} {destination}")
        numbers = {int(order) for order, _destination in steps}
        for (process_name, order), folders in clashes.items():
            if process_name == process and len(folders) > 1:
                numbers.add(int(order))
        if numbers:
            missing = [f"{number:02d}" for number in range(min(numbers), max(numbers) + 1) if number not in numbers]
            if missing:
                lines.append("Gap kept: " + ", ".join(missing))
    for (process, order), folders in sorted(clashes.items()):
        if len(folders) > 1:
            lines.append(f"sequences/{process} uses {order} twice: {', '.join(sorted(folders))}. Ray decides which one stays.")
    lines.append("")
    return "\n".join(lines)


def write_proposal(source: Path, dest: Path) -> Path:
    if not source.is_dir() or source.is_symlink():
        raise SystemExit("That folder was not found.")
    if not _outside(source, dest):
        raise SystemExit("Choose a proposal folder outside the source.")
    text = propose(source)
    dest.mkdir(parents=True, exist_ok=True)
    if not _outside(source, dest):
        raise SystemExit("Choose a proposal folder outside the source.")
    target = dest / "proposal.md"
    try:
        linked = target.is_symlink()
    except OSError as error:
        raise SystemExit("proposal.md could not be read.") from error
    if linked:
        raise SystemExit("proposal.md is a link. Refusing to write through it.")
    if target.exists():
        try:
            shared = target.stat().st_nlink > 1
        except OSError as error:
            raise SystemExit("proposal.md could not be read.") from error
        if shared:
            raise SystemExit("proposal.md is a hard link. Refusing to write through it.")
    fd, tmp_name = tempfile.mkstemp(prefix=".proposal-", suffix=".tmp", dir=dest)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_path, target)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return target


def main(argv: list[str]) -> int:
    args = list(argv[1:])
    if "--out" not in args:
        print("usage: python scanner/restructure.py <folder> --out <proposal-dir>", file=sys.stderr)
        return 2
    index = args.index("--out")
    if index + 1 >= len(args) or index == 0:
        print("usage: python scanner/restructure.py <folder> --out <proposal-dir>", file=sys.stderr)
        return 2
    folder = args[0]
    out = args[index + 1]
    extras = [item for item_index, item in enumerate(args) if item_index not in {0, index, index + 1}]
    if extras:
        print("usage: python scanner/restructure.py <folder> --out <proposal-dir>", file=sys.stderr)
        return 2
    try:
        target = write_proposal(Path(folder), Path(out))
    except SystemExit as error:
        print(str(error), file=sys.stderr)
        return 2
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
