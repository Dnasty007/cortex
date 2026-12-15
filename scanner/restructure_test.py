"""Read-only restructure proposal checks. Uses a temp folder, never a live home."""

from __future__ import annotations

import os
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
        self.assertEqual(list(self.out.glob(".proposal-*.tmp")), [])

    def test_a_proposal_inside_the_source_is_refused(self) -> None:
        before = snapshot(self.source)
        with self.assertRaises(SystemExit) as caught:
            write_proposal(self.source, self.source / "inside")
        self.assertIn("outside the source", str(caught.exception))
        self.assertEqual(snapshot(self.source), before)
        self.assertFalse((self.source / "inside" / "proposal.md").exists())

    def test_a_linked_proposal_does_not_change_the_source(self) -> None:
        inside = self.source / "notes" / "kept.md"
        write(inside, "source bytes\n")
        before = inside.read_bytes()
        source_before = snapshot(self.source)
        self.out.mkdir()
        try:
            os.symlink(inside, self.out / "proposal.md")
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("This account cannot create a symlink.")
            raise
        with self.assertRaises(SystemExit) as caught:
            write_proposal(self.source, self.out)
        self.assertIn("link", str(caught.exception))
        self.assertTrue((self.out / "proposal.md").is_symlink())
        self.assertEqual(inside.read_bytes(), before)
        self.assertEqual(snapshot(self.source), source_before)

    def test_a_hard_link_proposal_does_not_change_the_source(self) -> None:
        inside = self.source / "notes" / "kept.md"
        write(inside, "source bytes\n")
        before = inside.read_bytes()
        source_before = snapshot(self.source)
        self.out.mkdir()
        os.link(inside, self.out / "proposal.md")
        with self.assertRaises(SystemExit) as caught:
            write_proposal(self.source, self.out)
        self.assertIn("hard link", str(caught.exception))
        self.assertEqual(inside.read_bytes(), before)
        self.assertEqual((self.out / "proposal.md").read_bytes(), before)
        self.assertEqual(snapshot(self.source), source_before)

    def test_a_year_in_parentheses_is_not_a_numbered_copy(self) -> None:
        source = self.tmp / "copies"
        write(source / "notes (1).md", "one\n")
        write(source / "notes (2).md", "two\n")
        write(source / "report (2024).md", "a year\n")
        text = propose(source)
        one = text.split("path: notes (1).md", 1)[1].split("path:", 1)[0]
        two = text.split("path: notes (2).md", 1)[1].split("path:", 1)[0]
        year = text.split("path: report (2024).md", 1)[1].split("path:", 1)[0]
        self.assertIn("role: dead", one)
        self.assertIn("the name is a numbered copy", one)
        self.assertIn("role: dead", two)
        self.assertIn("the name is a numbered copy", two)
        self.assertIn("role: unknown", year)
        self.assertNotIn("role: dead", year)
        self.assertNotIn("numbered copy", year)

    def test_a_hidden_file_is_not_the_kept_duplicate(self) -> None:
        source = self.tmp / "anchors"
        write(source / ".same.md", "same words\n")
        write(source / "notes.md", "same words\n")
        write(source / "notes" / ".hidden.md", "folder match\n")
        write(source / "notes" / "visible.md", "folder match\n")
        text = propose(source)
        for label in ("notes.md", "notes/visible.md"):
            section = text.split(f"path: {label}", 1)[1].split("path:", 1)[0]
            self.assertNotIn("role: dead", section)
            self.assertNotIn("same sha256", section)

    def test_a_symlink_is_not_the_kept_duplicate(self) -> None:
        source = self.tmp / "links"
        write(source / "plain.md", "linked words\n")
        write(source / "copy.md", "linked words\n")
        try:
            os.symlink(source / "plain.md", source / "alias.md")
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("This account cannot create a symlink.")
            raise
        text = propose(source)
        alias = text.split("path: alias.md", 1)[1].split("path:", 1)[0]
        self.assertIn("symlink, not followed", alias)
        self.assertNotIn("role: dead", alias)
        self.assertNotIn("same sha256 as alias.md", text)
        copy = text.split("path: copy.md", 1)[1].split("path:", 1)[0]
        plain = text.split("path: plain.md", 1)[1].split("path:", 1)[0]
        self.assertNotIn("role: dead", copy)
        self.assertIn("role: dead", plain)
        self.assertIn("same sha256 as copy.md", plain)

    def test_phone_file_names_stay_distinct(self) -> None:
        source = self.tmp / "phones"
        first = "215-555-0101"
        second = "215-555-0199"
        write(source / f"{first}.md", "a\n")
        write(source / f"{second}.md", "b\n")
        text = propose(source)
        self.assertNotIn(first, text)
        self.assertNotIn(second, text)
        paths = [line for line in text.splitlines() if line.startswith("- path:")]
        self.assertEqual(len(paths), 2)
        self.assertNotEqual(paths[0], paths[1])
        self.assertTrue(all("[phone]-" in line and len(line.split("[phone]-", 1)[1]) >= 8 for line in paths))


if __name__ == "__main__":
    unittest.main()
