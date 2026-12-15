#!/usr/bin/env python3
"""Read-only walk test for a Cortex pack.

Checks manifest checksums and that STOP.json is the first entry in the
manifest read list. Does not write, accept a growth note, or start an agent.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from sequences import (
    SequenceError,
    missing_headings,
    parse_context_path,
    sequence_listing_errors,
    sequence_pairs,
)


def _regular(path: Path) -> bool:
    try:
        return path.is_file() and not path.is_symlink()
    except OSError:
        return False


def _birth_line(folder: Path) -> str:
    path = folder / "BIRTH.md"
    if not _regular(path):
        return ""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    marker = text.find(":::cortex")
    if marker != -1:
        close = text.find(":::", marker + len(":::cortex"))
        if close != -1:
            text = text[close + 3 :]
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _count_notes(folder: Path) -> int:
    if not folder.is_dir() or folder.is_symlink():
        return 0
    count = 0
    try:
        children = list(folder.iterdir())
    except OSError:
        return 0
    for child in children:
        if child.is_symlink() or not child.is_file():
            continue
        if child.suffix.casefold() == ".md":
            count += 1
    return count


def _check_verdict(step_dir: Path) -> str:
    for candidate in (step_dir / "check.md", step_dir / "output" / "check.md"):
        if not _regular(candidate):
            continue
        try:
            text = candidate.read_text(encoding="utf-8")
        except OSError:
            return "check file could not be read"
        first = ""
        for line in text.splitlines():
            if line.strip():
                first = line.strip()
                break
        if first == "pass" or first.startswith("fail:"):
            return first
        return "check file has no verdict"
    return "no check file"


def walk(folder: Path) -> tuple[str, bool]:
    lines: list[str] = []
    fails: list[str] = []
    manifest_path = folder / "manifest.json"
    if not _regular(manifest_path):
        return "fail: manifest.json is missing\n", False
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "fail: manifest.json could not be read\n", False
    if not isinstance(manifest, dict):
        return "fail: manifest.json could not be read\n", False
    read_list = manifest.get("read_list")
    if not isinstance(read_list, list) or not read_list or not all(isinstance(item, str) for item in read_list):
        fails.append("the manifest has no read list")
    elif read_list[0] != "STOP.json":
        fails.append("STOP.json is not the first entry in the manifest read list")
    else:
        lines.append("STOP.json is the first entry in the manifest read list")
    files = manifest.get("files") if isinstance(manifest.get("files"), list) else []
    matched = 0
    for item in files:
        if not isinstance(item, dict):
            fails.append("a manifest file entry is not an object")
            continue
        rel = str(item.get("path") or "").replace("\\", "/")
        parts = rel.split("/")
        if not rel or rel.startswith("/") or ".." in parts:
            fails.append("a manifest path is unsafe")
            continue
        path = folder.joinpath(*parts)
        if not _regular(path):
            fails.append(f"{rel} is missing")
            continue
        try:
            data = path.read_bytes()
        except OSError:
            fails.append(f"{rel} is missing")
            continue
        digest = hashlib.sha256(data).hexdigest()
        if digest != item.get("sha256") or len(data) != item.get("bytes"):
            fails.append(f"{rel} does not match its manifest sha256")
            continue
        matched += 1
        if parse_context_path(rel):
            missing = missing_headings(data.decode("utf-8", errors="replace"))
            if missing:
                fails.append(f"{rel} is missing {', '.join(missing)}")
    lines.append(f"checksums: {matched} match")
    pairs: list[tuple[Path, str]] = []
    disk_paths: list[str] | None = None
    try:
        pairs = sequence_pairs(folder)
        disk_paths = [posix for _path, posix in pairs]
    except SequenceError as error:
        fails.append(str(error))
    if disk_paths is not None:
        fails.extend(
            sequence_listing_errors(
                files,
                disk_paths,
                manifest.get("sequences"),
                check_index="sequences" in manifest,
            )
        )
    lines.append(f"birth: {_birth_line(folder)}")
    lines.append(f"growth_pending: {_count_notes(folder / 'growth' / 'pending')}")
    lines.append(f"growth_accepted: {_count_notes(folder / 'growth' / 'accepted')}")
    if pairs:
        shown = [posix.rsplit("/", 1)[0] for _path, posix in pairs]
        lines.append("sequences: " + ", ".join(shown))
        for path, posix in pairs:
            lines.append(f"check {posix.rsplit('/', 1)[0]}: {_check_verdict(path.parent)}")
    else:
        lines.append("sequences: none")
    for fail in fails:
        lines.append(f"fail: {fail}")
    return "\n".join(lines) + "\n", not fails


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python scanner/walk_test.py <pack>", file=sys.stderr)
        return 2
    folder = Path(argv[1])
    if not folder.is_dir() or folder.is_symlink():
        print("That folder was not found.", file=sys.stderr)
        return 2
    report, ok = walk(folder)
    sys.stdout.write(report)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
