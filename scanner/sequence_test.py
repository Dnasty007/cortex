"""Sequence, walk-test, and router checks. Uses a temp folder, never a live home."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

from cortex_pack import write_pack  # noqa: E402
from pack_brain import PackError, build_pack, contract_body, install_pack  # noqa: E402
import walk_test  # noqa: E402

PATTERN_LOCK = "b171a331b51288424e50c57f3e8b52a1c0b60e2dac0041be270d88b9dff0a19f"
SEALED_SKILL_PATHS = [
    "STOP.json",
    "ASK.json",
    "ASK.md",
    "START.md",
    "GROW.md",
    "skills/general/demo/SKILL.md",
    "memories/USER.md",
    "memories/MEMORY.md",
    "SOUL.md",
    "BIRTH.md",
    "brain-query.mjs",
]


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def context(extra: str = "") -> str:
    return (
        "# Step\n\n"
        "## Inputs\n"
        "- `inbox/a.md`\n\n"
        "## Process\n"
        "1. Read it.\n"
        f"{extra}"
        "## Outputs\n"
        "- `notes.md`\n\n"
        "## Check\n"
        "A person reads the notes.\n"
    )


class SequenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="cortex-seq-"))
        self.home = self.tmp / "home"
        self.out = self.tmp / "pack"
        self.dest = self.tmp / "away" / "agent"
        self.lock = self.tmp / "pattern.lock"
        self.lock.write_text(PATTERN_LOCK + "\n", encoding="utf-8")
        self._old_lock = os.environ.get("CORTEX_PATTERN_LOCK")
        os.environ["CORTEX_PATTERN_LOCK"] = str(self.lock)
        write(self.home / "SOUL.md", "Voice stays plain.\n")
        write(self.home / "memories" / "USER.md", "A person.\n")
        write(self.home / "memories" / "MEMORY.md", "The work continues.\n")
        write(self.home / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")

    def tearDown(self) -> None:
        if self._old_lock is None:
            os.environ.pop("CORTEX_PATTERN_LOCK", None)
        else:
            os.environ["CORTEX_PATTERN_LOCK"] = self._old_lock
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _steps(self, include_gap: bool = True) -> None:
        write(self.home / "sequences" / "collect" / "01_collect" / "CONTEXT.md", context())
        write(self.home / "sequences" / "collect" / "01_collect" / "output" / "note.md", "leave this product\n")
        write(
            self.home / "sequences" / "collect" / "02_draft" / "CONTEXT.md",
            context("Send ray@example.com the draft.\n"),
        )
        if include_gap:
            write(self.home / "sequences" / "collect" / "05_check" / "CONTEXT.md", context())

    def _duplicate(self) -> None:
        write(self.home / "sequences" / "collect" / "02_draft" / "CONTEXT.md", context())
        write(self.home / "sequences" / "collect" / "02_check" / "CONTEXT.md", context())

    def test_skills_only_sealed_pack_keeps_its_file_order_and_contract(self) -> None:
        manifest = build_pack(self.home, self.out, "Fixture")
        self.assertEqual([item["path"] for item in manifest["files"]], SEALED_SKILL_PATHS)
        self.assertNotIn("sequences", manifest)
        self.assertEqual(manifest["read"], "full-file")
        self.assertEqual(manifest["read_list"][0], "STOP.json")
        raw = json.loads(contract_body(manifest))
        self.assertEqual(set(raw), {"files", "home", "jobs_left_behind", "pattern_sha256", "read"})
        self.assertEqual(raw["read"], "full-file")
        copy = json.loads(json.dumps(manifest))
        copy.pop("read_list")
        self.assertEqual(contract_body(copy), contract_body(manifest))
        report, ok = walk_test.walk(self.out)
        self.assertTrue(ok)
        self.assertIn("STOP.json is the first entry in the manifest read list", report)
        self.assertIn("sequences: none", report)

    def test_skills_only_portable_pack_keeps_stop_last_in_files(self) -> None:
        source = self.tmp / "skills-src"
        write(source / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        before = (source / "skills" / "general" / "demo" / "SKILL.md").read_bytes()
        manifest = write_pack(source, self.out)
        self.assertEqual((source / "skills" / "general" / "demo" / "SKILL.md").read_bytes(), before)
        paths = [item["path"] for item in manifest["files"]]
        self.assertEqual(paths[0], "skills/general/demo/SKILL.md")
        self.assertEqual(paths[-1], "STOP.json")
        self.assertNotIn("sequences", manifest)
        self.assertEqual(manifest["read_list"][0], "STOP.json")
        self.assertEqual(manifest["read"], "full-file")

    def test_gaps_pack_in_numeric_order_and_leave_the_product(self) -> None:
        self._steps()
        before = (self.home / "sequences" / "collect" / "01_collect" / "output" / "note.md").read_bytes()
        manifest = build_pack(self.home, self.out, "Fixture")
        self.assertEqual((self.home / "sequences" / "collect" / "01_collect" / "output" / "note.md").read_bytes(), before)
        orders = [step["order"] for step in manifest["sequences"][0]["steps"]]
        self.assertEqual(orders, ["01", "02", "05"])
        paths = [item["path"] for item in manifest["files"]]
        self.assertNotIn("sequences/collect/01_collect/output/note.md", paths)
        packed = (self.out / "sequences" / "collect" / "02_draft" / "CONTEXT.md").read_text(encoding="utf-8")
        self.assertNotIn("ray@example.com", packed)
        self.assertIn("[email]", packed)
        self.assertIn("brain-region: frontal-l", packed)
        self.assertIn("type: guide", packed)
        blob = "\n".join(path.read_text(encoding="utf-8") for path in self.out.rglob("*") if path.is_file())
        self.assertNotIn("leave this product", blob)
        raw = json.loads(contract_body(manifest))
        self.assertEqual(set(raw), {"files", "home", "jobs_left_behind", "pattern_sha256", "read"})
        self.assertTrue(any(item["path"].endswith("/02_draft/CONTEXT.md") for item in raw["files"]))
        copy = json.loads(json.dumps(manifest))
        copy.pop("sequences")
        copy.pop("read_list")
        self.assertEqual(contract_body(copy), contract_body(manifest))
        installed = install_pack(self.out, self.dest)
        self.assertTrue(installed["ok"])
        self.assertTrue((self.dest / "sequences" / "collect" / "05_check" / "CONTEXT.md").is_file())
        self.assertFalse((self.dest / "sequences" / "collect" / "01_collect" / "output" / "note.md").exists())
        report, ok = walk_test.walk(self.out)
        self.assertTrue(ok, report)
        self.assertIn("sequences: sequences/collect/01_collect, sequences/collect/02_draft, sequences/collect/05_check", report)
        self.assertIn("no check file", report)

    def test_portable_gaps_and_a_sequences_only_pack(self) -> None:
        source = self.tmp / "portable"
        write(source / "sequences" / "collect" / "01_collect" / "CONTEXT.md", context())
        write(source / "sequences" / "collect" / "02_draft" / "CONTEXT.md", context())
        write(source / "sequences" / "collect" / "05_check" / "CONTEXT.md", context())
        write(source / "sequences" / "collect" / "01_collect" / "output" / "note.md", "leave this product\n")
        manifest = write_pack(source, self.out)
        self.assertEqual([step["order"] for step in manifest["sequences"][0]["steps"]], ["01", "02", "05"])
        self.assertFalse((self.out / "sequences" / "collect" / "01_collect" / "output" / "note.md").exists())
        self.assertEqual(manifest["read_list"][0], "STOP.json")
        report, ok = walk_test.walk(self.out)
        self.assertTrue(ok, report)

    def test_duplicate_numbers_fail_both_packers_and_the_walk(self) -> None:
        self._duplicate()
        with self.assertRaises(PackError) as sealed:
            build_pack(self.home, self.out, "Fixture")
        message = str(sealed.exception)
        self.assertIn("share 02", message)
        self.assertIn("sequences/collect/02_check", message)
        self.assertIn("sequences/collect/02_draft", message)
        self.assertFalse(self.out.exists())
        source = self.tmp / "portable"
        write(source / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        write(source / "sequences" / "collect" / "02_draft" / "CONTEXT.md", context())
        write(source / "sequences" / "collect" / "02_check" / "CONTEXT.md", context())
        portable_out = self.tmp / "portable-pack"
        with self.assertRaises(SystemExit) as portable:
            write_pack(source, portable_out)
        portable_message = str(portable.exception)
        self.assertIn("share 02", portable_message)
        self.assertIn("sequences/collect/02_check", portable_message)
        self.assertIn("sequences/collect/02_draft", portable_message)
        self.assertFalse(portable_out.exists())
        shutil.rmtree(self.home / "sequences")
        self._steps(include_gap=False)
        built = build_pack(self.home, self.out, "Fixture")
        self.assertEqual([step["order"] for step in built["sequences"][0]["steps"]], ["01", "02"])
        write(self.out / "sequences" / "collect" / "02_check" / "CONTEXT.md", context())
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("fail: Two steps in sequences/collect share 02:", report)
        self.assertIn("sequences/collect/02_check", report)
        self.assertIn("sequences/collect/02_draft", report)

    def test_a_missing_heading_fails_the_walk_and_a_byte_change_fails_the_checksum(self) -> None:
        write(self.home / "sequences" / "collect" / "01_collect" / "CONTEXT.md", "# Step\n\n## Inputs\n- `a.md`\n")
        manifest = build_pack(self.home, self.out, "Fixture")
        self.assertEqual(manifest["sequences"][0]["steps"][0]["order"], "01")
        before = sorted((path.relative_to(self.out).as_posix(), path.read_bytes()) for path in self.out.rglob("*") if path.is_file())
        report, ok = walk_test.walk(self.out)
        after = sorted((path.relative_to(self.out).as_posix(), path.read_bytes()) for path in self.out.rglob("*") if path.is_file())
        self.assertEqual(before, after)
        self.assertFalse(ok)
        self.assertIn("missing ## Process, ## Outputs, ## Check", report)
        target = self.out / "SOUL.md"
        target.write_bytes(target.read_bytes() + b"\nchanged\n")
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("SOUL.md does not match its manifest sha256", report)

    def test_router_writes_a_pointer_and_does_not_replace_an_existing_file(self) -> None:
        manifest = build_pack(self.home, self.out, "Fixture", router=True)
        self.assertFalse((self.home / "AGENTS.md").exists())
        pointer = (self.out / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("BIRTH.md", pointer)
        self.assertIn("START.md", pointer)
        self.assertIn("STOP.json", pointer)
        self.assertLess(pointer.count("\n"), 60)
        self.assertIn("AGENTS.md", manifest["read_list"])
        self.assertEqual(manifest["read_list"][0], "STOP.json")
        owned = self.tmp / "owned"
        write(owned / "SOUL.md", "Voice stays plain.\n")
        write(owned / "memories" / "USER.md", "A person.\n")
        write(owned / "memories" / "MEMORY.md", "The work continues.\n")
        write(owned / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        write(owned / "AGENTS.md", "Owned by the source.\n")
        before = (owned / "AGENTS.md").read_bytes()
        owned_out = self.tmp / "owned-pack"
        packed = build_pack(owned, owned_out, "Fixture", router=True)
        self.assertEqual((owned / "AGENTS.md").read_bytes(), before)
        paths = [item["path"] for item in packed["files"]]
        self.assertNotIn("AGENTS.md", paths)
        source = self.tmp / "portable"
        write(source / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        portable = write_pack(source, self.tmp / "portable-pack", router=True)
        text = (self.tmp / "portable-pack" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("BIRTH.md", text)
        self.assertIn("START.md", text)
        self.assertEqual(portable["read_list"][0], "STOP.json")
        write(source / "AGENTS.md", "Owned by the source.\n")
        before_portable = (source / "AGENTS.md").read_bytes()
        replaced = write_pack(source, self.tmp / "portable-kept", router=True)
        self.assertEqual((source / "AGENTS.md").read_bytes(), before_portable)
        self.assertNotIn("AGENTS.md", [item["path"] for item in replaced["files"]])


if __name__ == "__main__":
    unittest.main()
