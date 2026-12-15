"""Numbered sequence paths for the packers and the walk test.

Reads a folder. Does not write, pack, or install.
"""

from __future__ import annotations

import re
from pathlib import Path


class SequenceError(Exception):
    """A numbered sequence breaks a pack rule."""


PROCESS_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
STEP_NAME = re.compile(r"^(\d{2})_([a-z0-9]+(?:-[a-z0-9]+)*)$")
HEADINGS = ("## Inputs", "## Process", "## Outputs", "## Check")
ROUTER_BODY = """# Agents

This file points at the Cortex brain. BIRTH.md is the birth ritual. START.md says how to open this folder.

The manifest read list begins with STOP.json. Read that entry first, then BIRTH.md, then GROW.md.

Open a skill only when its title is the task. Open one sequence step, the CONTEXT.md under sequences/, only for the step you are on.
"""

PORTABLE_ROUTER_BODY = """# Agents

This file points at the Cortex brain. BIRTH.md is the birth ritual.

The manifest read list begins with STOP.json. Read that entry first, then BIRTH.md, then GROW.md.

Open a skill only when its title is the task. Open one sequence step, the CONTEXT.md under sequences/, only for the step you are on.
"""


def _step_parts(name: str) -> tuple[str, str] | None:
    """Return (order, slug) for a step folder from 01 to 99."""
    match = STEP_NAME.fullmatch(name)
    if not match:
        return None
    order = int(match.group(1))
    if order < 1 or order > 99:
        return None
    return match.group(1), match.group(2)


def parse_context_path(posix: str) -> tuple[str, int, str] | None:
    parts = posix.replace("\\", "/").split("/")
    if len(parts) != 4 or parts[0] != "sequences" or parts[3] != "CONTEXT.md":
        return None
    process, step = parts[1], parts[2]
    if not PROCESS_NAME.fullmatch(process):
        return None
    parsed = _step_parts(step)
    if not parsed:
        return None
    return process, int(parsed[0]), "/".join(parts)


def is_sequence_context(posix: str) -> bool:
    return parse_context_path(posix) is not None


def _duplicate_message(process: str, order: str, folders: list[str]) -> str:
    return f"Two steps in sequences/{process} share {order}: {', '.join(folders)}"


def _context_file(context: Path, root_real: Path) -> bool:
    try:
        if context.is_symlink() or not context.is_file():
            return False
        return context.resolve().is_relative_to(root_real)
    except (OSError, ValueError):
        return False


def sequence_pairs(root: Path) -> list[tuple[Path, str]]:
    """Return each CONTEXT.md as (source file, posix path), in step order.

    Every step folder named NN_slug counts toward a duplicate NN, even when it
    has no CONTEXT.md. A CONTEXT.md is returned only when that file is present.
    Step 00 is rejected. A folder whose name starts with a digit but is not
    NN_slug is an error. Gaps in the numbers are kept.
    """
    base = root / "sequences"
    try:
        exists = base.exists()
        linked = base.is_symlink()
        is_dir = base.is_dir()
    except OSError as error:
        raise SequenceError("The sequences folder could not be read.") from error
    if not exists or linked or not is_dir:
        return []
    grouped: dict[tuple[str, str], list[str]] = {}
    found: list[tuple[str, int, str, Path]] = []
    problems: list[str] = []
    try:
        processes = list(base.iterdir())
    except OSError as error:
        raise SequenceError("The sequences folder could not be read.") from error
    try:
        root_real = root.resolve()
    except OSError as error:
        raise SequenceError("The sequences folder could not be read.") from error
    for process_dir in processes:
        try:
            process_link = process_dir.is_symlink()
            process_dir_ok = process_dir.is_dir()
        except OSError:
            continue
        if process_link or not process_dir_ok:
            continue
        if process_dir.name.startswith(".") or not PROCESS_NAME.fullmatch(process_dir.name):
            continue
        try:
            steps = list(process_dir.iterdir())
        except OSError as error:
            raise SequenceError(f"sequences/{process_dir.name} could not be read.") from error
        for step_dir in steps:
            try:
                step_link = step_dir.is_symlink()
                step_dir_ok = step_dir.is_dir()
            except OSError:
                continue
            if step_link or not step_dir_ok:
                continue
            folder = f"sequences/{process_dir.name}/{step_dir.name}"
            parsed = _step_parts(step_dir.name)
            if parsed:
                order, _slug = parsed
                grouped.setdefault((process_dir.name, order), []).append(folder)
                context = step_dir / "CONTEXT.md"
                if _context_file(context, root_real):
                    found.append((process_dir.name, int(order), f"{folder}/CONTEXT.md", context))
                continue
            if not step_dir.name[:1].isdigit():
                continue
            if STEP_NAME.fullmatch(step_dir.name):
                problems.append(f"{folder} is not a step from 01 to 99")
            else:
                problems.append(f"{folder} is not a step folder named NN_slug")
    errors = [
        _duplicate_message(process, order, sorted(folders))
        for (process, order), folders in sorted(grouped.items())
        if len(folders) > 1
    ]
    if problems or errors:
        raise SequenceError(" ".join(sorted(problems) + errors))
    found.sort(key=lambda item: (item[0], item[1], item[2]))
    return [(path, posix) for _process, _order, posix, path in found]


def sequences_index(files: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for item in files:
        if not isinstance(item, dict):
            continue
        parsed = parse_context_path(str(item.get("path") or ""))
        if not parsed:
            continue
        process, order, path = parsed
        slug = _step_parts(path.split("/")[2])
        groups.setdefault(process, []).append(
            {
                "order": f"{order:02d}",
                "slug": slug[1] if slug else "",
                "path": path,
                "sha256": str(item.get("sha256") or ""),
            }
        )
    index = []
    for process in sorted(groups):
        steps = sorted(groups[process], key=lambda step: (int(step["order"]), step["slug"]))
        index.append({"name": process, "steps": steps})
    return index


def build_read_list(files: list[dict]) -> list[str]:
    present: list[str] = []
    seen: set[str] = set()
    for item in files:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "").replace("\\", "/")
        if path and path not in seen:
            present.append(path)
            seen.add(path)
    have = set(present)
    ordered: list[str] = []

    def add(path: str) -> None:
        if path in have and path not in ordered:
            ordered.append(path)

    for path in ("STOP.json", "ASK.json", "BIRTH.md", "GROW.md", "HERMES-HANDOFF.md"):
        add(path)
    for path in sorted(path for path in have if path in {"AGENTS.md", "CLAUDE.md", "SOUL.md"}):
        add(path)
    for path in ("memories/MEMORY.md", "memories/USER.md"):
        add(path)
    for path in present:
        if path.endswith("/SKILL.md"):
            add(path)
    steps = [parsed for path in present if (parsed := parse_context_path(path))]
    for _process, _order, path in sorted(steps, key=lambda row: (row[0], row[1], row[2])):
        add(path)
    return ordered


def missing_headings(text: str) -> list[str]:
    lines = {line.strip() for line in text.splitlines()}
    return [heading for heading in HEADINGS if heading not in lines]


def sequence_listing_errors(
    files: list,
    disk_paths: list[str],
    sequences: object = None,
    *,
    check_index: bool = False,
) -> list[str]:
    """Compare step CONTEXT.md files on disk with the manifest.

    A step file on disk that is not in manifest.files is an error. When
    manifest.sequences is present, its order, slug, path, and sha256 are
    checked against the packed file. A step listed only in that index and
    missing on disk is an error. A file listed in manifest.files and missing
    on disk is left to the checksum loop.
    """
    listed: dict[str, dict] = {}
    for item in files:
        if not isinstance(item, dict):
            continue
        rel = str(item.get("path") or "").replace("\\", "/")
        if parse_context_path(rel):
            listed[rel] = item
    errors: list[str] = []
    for posix in disk_paths:
        if posix not in listed:
            errors.append(f"{posix} is not in the manifest")
    if not check_index:
        return errors
    if not isinstance(sequences, list):
        errors.append("manifest.sequences is not a list")
        return errors
    seen: set[str] = set()
    for process in sequences:
        if not isinstance(process, dict):
            errors.append("a manifest sequence is not an object")
            continue
        name = str(process.get("name") or "")
        steps = process.get("steps")
        if not isinstance(steps, list):
            errors.append(f"{name or 'a process'} has no sequence steps")
            continue
        for step in steps:
            if not isinstance(step, dict):
                errors.append("a manifest sequence step is not an object")
                continue
            path = str(step.get("path") or "").replace("\\", "/")
            parsed = parse_context_path(path)
            if not parsed:
                errors.append(f"{path or 'a sequence step'} is not a sequence step")
                continue
            process_name, order, _full = parsed
            seen.add(path)
            slug = _step_parts(path.split("/")[2])
            slug_text = slug[1] if slug else ""
            if name != process_name:
                errors.append(f"{path} is listed under the wrong process")
            if str(step.get("order") or "") != f"{order:02d}":
                errors.append(f"{path} has the wrong sequence order")
            if str(step.get("slug") or "") != slug_text:
                errors.append(f"{path} has the wrong sequence slug")
            row = listed.get(path)
            if row is None:
                errors.append(f"{path} is listed in manifest.sequences but is not in the manifest files")
                if path not in disk_paths:
                    errors.append(f"{path} is missing")
            elif str(step.get("sha256") or "") != str(row.get("sha256") or ""):
                errors.append(f"{path} does not match its manifest sequence sha256")
    for path in sorted(listed):
        if path not in seen:
            errors.append(f"{path} is not in manifest.sequences")
    return errors
