"""Read-only restructure proposal checks. Uses a temp folder, never a live home."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from restructure import propose, write_proposal


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def snapshot(folder: Path) -> list[tuple[str, bytes]]:
    rows = []
    for path in folder.rglob("*"):
        if path.is_file() and not path.is_symlink():
            rows.append((path.relative_to(folder).as_posix(), path.read_bytes()))
    return sorted(rows)


class RestructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="cortex-restructure-"))
        self.source = self.tmp / "source"
        self.out = self.tmp / "proposal"
        write(self.source / "README.md", "Read me.\n")
        write(self.source / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        write(self.source / "sequences" / "collect" / "01_collect" / "CONTEXT.md", "# Collect\n\n## Inputs\n\n## Process\n\n## Outputs\n\n## Check\n")
        write(self.source / "sequences" / "collect" / "05_check" / "CONTEXT.md", "# Check\n")
        write(self.source / "sequences" / "collect" / "01_collect" / "output" / "note.md", "a product\n")
        write(self.source / "notes" / "thoughts.md", "just a note\n")
        write(self.source / "notes" / "old notes.md", "not a backup name\n")
        write(self.source / "notes" / "backup-plan.md", "a real plan\n")
        write(self.source / "notes" / "notes.bak", "old bytes\n")
        write(self.source / "a" / "same.md", "same words\n")
        write(self.source / "b" / "same.md", "same words\n")
        write(self.source / "secrets" / "body.md", "token: sk-abcdefghijklmnopqrstuvwxyz\n")
        write(self.source / "mail" / "ray@example.com.md", "hello\n")
        write(self.source / ".git" / "hidden.txt", "token: sk-abcdefghijklmnopqrstuvwxyz\n")
        write(self.source / "sequences" / "collect" / "02_draft" / "CONTEXT.md", "# Draft\n")
        write(self.source / "sequences" / "collect" / "02_check" / "CONTEXT.md", "# Other\n")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_proposal_places_known_roles_and_leaves_the_source(self) -> None:
        before = snapshot(self.source)
        text = propose(self.source)
        self.assertEqual(snapshot(self.source), before)
        self.assertIn("role: catalog", text)
        self.assertIn("destination: README.md", text)
        self.assertIn("path: skills/general/demo/SKILL.md", text)
        self.assertIn("role: factory", text)
        self.assertIn("destination: skills/general/demo/SKILL.md", text)
        self.assertIn("path: sequences/collect/01_collect/CONTEXT.md", text)
        self.assertIn("role: contract", text)
        self.assertIn("destination: sequences/collect/01_collect/CONTEXT.md", text)
        self.assertIn("path: sequences/collect/01_collect/output/note.md", text)
        self.assertIn("role: product", text)
        self.assertIn("destination: left behind", text)
        self.assertIn("path: notes/thoughts.md", text)
        self.assertIn("role: unknown", text)
        self.assertIn("destination: Ray decides", text)
        self.assertIn("path: notes/old notes.md", text)
        self.assertIn("path: notes/backup-plan.md", text)
        self.assertNotIn("role: dead\n  destination: archive, not deleted\n  evidence: no placement", text)
        thoughts = text.split("path: notes/thoughts.md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: unknown", thoughts)
        self.assertIn("destination: Ray decides", thoughts)
        self.assertNotIn("role: dead", thoughts)
        old = text.split("path: notes/old notes.md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: unknown", old)
        plan = text.split("path: notes/backup-plan.md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: unknown", plan)
        backup = text.split("path: notes/notes.bak", 1)[1].split("path:", 1)[0]
        self.assertIn("role: dead", backup)
        self.assertIn("the name ends with .bak", backup)
        duplicate = text.split("path: b/same.md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: dead", duplicate)
        self.assertIn("same sha256 as a/same.md", duplicate)
        kept = text.split("path: a/same.md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: unknown", kept)
        clash = text.split("path: sequences/collect/02_draft/CONTEXT.md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: contract", clash)
        self.assertIn("destination: Ray decides", clash)
        self.assertIn("sequences/collect/02_check", clash)
        self.assertIn("sequences/collect/02_draft", clash)
        self.assertIn("shares 02", clash)
        self.assertIn("Gap kept: 03, 04", text)
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz", text)
        self.assertNotIn("ray@example.com", text)
        self.assertIn("[email]", text)
        self.assertNotIn("hidden.txt", text)
        target = write_proposal(self.source, self.out)
        self.assertEqual(snapshot(self.source), before)
        self.assertEqual(target, self.out / "proposal.md")
        self.assertEqual(target.read_text(encoding="utf-8"), text)

    def test_a_proposal_inside_the_source_is_refused(self) -> None:
        before = snapshot(self.source)
        with self.assertRaises(SystemExit) as caught:
            write_proposal(self.source, self.source / "inside")
        self.assertIn("outside the source", str(caught.exception))
        self.assertEqual(snapshot(self.source), before)
        self.assertFalse((self.source / "inside" / "proposal.md").exists())


if __name__ == "__main__":
    unittest.main()
