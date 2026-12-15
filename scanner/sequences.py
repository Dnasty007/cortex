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
ROUTER_MARK = "This file points at the Cortex brain."

ROUTER_BODY = """# Agents

This file points at the Cortex brain. BIRTH.md is the birth ritual. START.md says how to open this folder.

The manifest read list begins with STOP.json. Read that entry first, then BIRTH.md, then GROW.md.

Open a skill only when its title is the task. Open one sequence step, the CONTEXT.md under sequences/, only for the step you are on.
"""


def parse_context_path(posix: str) -> tuple[str, int, str] | None:
    parts = posix.replace("\\", "/").split("/")
    if len(parts) != 4 or parts[0] != "sequences" or parts[3] != "CONTEXT.md":
        return None
    process, step = parts[1], parts[2]
    if not PROCESS_NAME.fullmatch(process):
        return None
    match = STEP_NAME.fullmatch(step)
    if not match:
        return None
    return process, int(match.group(1)), "/".join(parts)


def is_sequence_context(posix: str) -> bool:
    return parse_context_path(posix) is not None


def _duplicate_message(process: str, order: str, folders: list[str]) -> str:
    return f"Two steps in sequences/{process} share {order}: {', '.join(folders)}"


def sequence_pairs(root: Path) -> list[tuple[Path, str]]:
    """Return each CONTEXT.md as (source file, posix path), in step order.

    A repeated NN inside one process raises SequenceError and names the folders.
    Gaps in the numbers are kept.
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
            match = STEP_NAME.fullmatch(step_dir.name)
            if not match:
                continue
            context = step_dir / "CONTEXT.md"
            try:
                context_link = context.is_symlink()
                context_file = context.is_file()
            except OSError:
                continue
            if context_link or not context_file:
                continue
            try:
                if not context.resolve().is_relative_to(root_real):
                    continue
            except (OSError, ValueError):
                continue
            order = match.group(1)
            folder = f"sequences/{process_dir.name}/{step_dir.name}"
            grouped.setdefault((process_dir.name, order), []).append(folder)
            found.append((process_dir.name, int(order), f"{folder}/CONTEXT.md", context))
    errors = [
        _duplicate_message(process, order, sorted(folders))
        for (process, order), folders in sorted(grouped.items())
        if len(folders) > 1
    ]
    if errors:
        raise SequenceError(" ".join(errors))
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
        groups.setdefault(process, []).append(
            {
                "order": f"{order:02d}",
                "slug": path.split("/")[2],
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


def is_router_pointer(text: str) -> bool:
    return ROUTER_MARK in text
