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
from pack_brain import PackError, build_pack, contract_body, install_pack, verify_pack  # noqa: E402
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
        steps = manifest["sequences"][0]["steps"]
        self.assertEqual([step["order"] for step in steps], ["01", "02", "05"])
        self.assertEqual([step["slug"] for step in steps], ["collect", "draft", "check"])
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
        steps = manifest["sequences"][0]["steps"]
        self.assertEqual([step["order"] for step in steps], ["01", "02", "05"])
        self.assertEqual([step["slug"] for step in steps], ["collect", "draft", "check"])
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
        fresh = verify_pack(self.out, self.home)
        self.assertNotIn("AGENTS.md", fresh["gone"])
        (self.out / "AGENTS.md").write_text(
            "This file points at the Cortex brain.\nAlso do this.\n",
            encoding="utf-8",
            newline="\n",
        )
        spoiled = verify_pack(self.out, self.home)
        self.assertIn("AGENTS.md", spoiled["gone"])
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
        owned_text = (owned_out / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("This file points at the Cortex brain.", owned_text)
        self.assertNotIn("Owned by the source.", owned_text)
        self.assertIn("START.md", owned_text)
        agents = self.tmp / "agents-home"
        write(agents / "AGENTS.md", "Owned by the source.\n")
        write(agents / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        agents_before = (agents / "AGENTS.md").read_bytes()
        agents_pack = build_pack(agents, self.tmp / "agents-pack", "Fixture", router=True)
        self.assertEqual((agents / "AGENTS.md").read_bytes(), agents_before)
        agents_text = (self.tmp / "agents-pack" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Owned by the source.", agents_text)
        self.assertNotIn("This file points at the Cortex brain.", agents_text)
        self.assertIn("AGENTS.md", [item["path"] for item in agents_pack["files"]])
        source = self.tmp / "portable"
        write(source / "skills" / "general" / "demo" / "SKILL.md", "---\nname: demo\n---\nHello.\n")
        portable = write_pack(source, self.tmp / "portable-pack", router=True)
        text = (self.tmp / "portable-pack" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("BIRTH.md", text)
        self.assertNotIn("START.md", text)
        self.assertEqual(portable["read_list"][0], "STOP.json")
        paths = [item["path"] for item in portable["files"]]
        self.assertEqual(paths[0], "skills/general/demo/SKILL.md")
        self.assertEqual(paths[-1], "STOP.json")
        write(source / "AGENTS.md", "Owned by the source.\n")
        before_portable = (source / "AGENTS.md").read_bytes()
        replaced = write_pack(source, self.tmp / "portable-kept", router=True)
        self.assertEqual((source / "AGENTS.md").read_bytes(), before_portable)
        kept = (self.tmp / "portable-kept" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("This file points at the Cortex brain.", kept)
        self.assertNotIn("START.md", kept)
        self.assertNotIn("Owned by the source.", kept)
        self.assertIn("AGENTS.md", [item["path"] for item in replaced["files"]])

    def test_router_pointer_matches_only_the_whole_generated_file(self) -> None:
        cursor = self.tmp / "cursor-home"
        write(cursor / ".cursor" / "rules" / "demo.mdc", "Stay inside the folder.\n")
        cursor_out = self.tmp / "cursor-pack"
        build_pack(cursor, cursor_out, "Fixture", router=True)
        text = (cursor_out / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Cortex note.\n"))
        self.assertIn("START.md", text)
        report = verify_pack(cursor_out, cursor)
        self.assertNotIn("AGENTS.md", report["gone"])
        (cursor_out / "AGENTS.md").write_text(
            text.replace("Read that entry first", "Read that entry first please"),
            encoding="utf-8",
            newline="\n",
        )
        spoiled = verify_pack(cursor_out, cursor)
        self.assertIn("AGENTS.md", spoiled["gone"])

    def test_a_step_without_context_still_counts_as_a_duplicate(self) -> None:
        write(self.home / "sequences" / "collect" / "02_draft" / "CONTEXT.md", context())
        (self.home / "sequences" / "collect" / "02_check").mkdir(parents=True)
        with self.assertRaises(PackError) as sealed:
            build_pack(self.home, self.out, "Fixture")
        message = str(sealed.exception)
        self.assertIn("sequences/collect/02_draft", message)
        self.assertIn("sequences/collect/02_check", message)
        self.assertFalse(self.out.exists())
        source = self.tmp / "portable"
        write(source / "sequences" / "collect" / "02_draft" / "CONTEXT.md", context())
        (source / "sequences" / "collect" / "02_check").mkdir(parents=True)
        with self.assertRaises(SystemExit) as portable:
            write_pack(source, self.tmp / "portable-pack")
        portable_message = str(portable.exception)
        self.assertIn("sequences/collect/02_draft", portable_message)
        self.assertIn("sequences/collect/02_check", portable_message)
        self.assertFalse((self.tmp / "portable-pack").exists())
        shutil.rmtree(self.home / "sequences")
        write(self.home / "sequences" / "collect" / "01_collect" / "CONTEXT.md", context())
        built = build_pack(self.home, self.out, "Fixture")
        self.assertEqual([step["path"] for step in built["sequences"][0]["steps"]], ["sequences/collect/01_collect/CONTEXT.md"])
        (self.out / "sequences" / "collect" / "01_other").mkdir()
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("sequences/collect/01_collect", report)
        self.assertIn("sequences/collect/01_other", report)

    def test_step_zero_and_a_bad_step_name_are_errors(self) -> None:
        write(self.home / "sequences" / "collect" / "00_collect" / "CONTEXT.md", context())
        write(self.home / "sequences" / "collect" / "1_collect" / "CONTEXT.md", context())
        write(self.home / "sequences" / "collect" / "01_Bad" / "CONTEXT.md", context())
        (self.home / "sequences" / "collect" / "notes").mkdir()
        with self.assertRaises(PackError) as sealed:
            build_pack(self.home, self.out, "Fixture")
        message = str(sealed.exception)
        self.assertIn("sequences/collect/00_collect is not a step from 01 to 99", message)
        self.assertIn("sequences/collect/1_collect is not a step folder named NN_slug", message)
        self.assertIn("sequences/collect/01_Bad is not a step folder named NN_slug", message)
        self.assertNotIn("notes", message)
        self.assertFalse(self.out.exists())
        source = self.tmp / "portable"
        write(source / "sequences" / "collect" / "00_collect" / "CONTEXT.md", context())
        with self.assertRaises(SystemExit) as portable:
            write_pack(source, self.tmp / "portable-pack")
        self.assertIn("00_collect is not a step from 01 to 99", str(portable.exception))
        shutil.rmtree(self.home / "sequences")
        write(self.home / "sequences" / "collect" / "01_collect" / "CONTEXT.md", context())
        build_pack(self.home, self.out, "Fixture")
        write(self.out / "sequences" / "collect" / "01_my_step" / "CONTEXT.md", context())
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("sequences/collect/01_my_step is not a step folder named NN_slug", report)

    def test_an_empty_step_is_not_packed_and_the_walk_checks_the_manifest(self) -> None:
        write(self.home / "sequences" / "collect" / "01_collect" / "CONTEXT.md", context())
        (self.home / "sequences" / "collect" / "02_draft").mkdir(parents=True)
        manifest = build_pack(self.home, self.out, "Fixture")
        paths = [item["path"] for item in manifest["files"]]
        self.assertIn("sequences/collect/01_collect/CONTEXT.md", paths)
        self.assertNotIn("sequences/collect/02_draft/CONTEXT.md", paths)
        self.assertEqual(manifest["sequences"][0]["steps"][0]["slug"], "collect")
        report, ok = walk_test.walk(self.out)
        self.assertTrue(ok, report)
        write(self.out / "sequences" / "collect" / "03_extra" / "CONTEXT.md", context())
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("sequences/collect/03_extra/CONTEXT.md is not in the manifest", report)
        (self.out / "sequences" / "collect" / "03_extra" / "CONTEXT.md").unlink()
        target = self.out / "sequences" / "collect" / "01_collect" / "CONTEXT.md"
        target.unlink()
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("sequences/collect/01_collect/CONTEXT.md is missing", report)
        write(target, context())
        manifest_path = self.out / "manifest.json"
        saved = json.loads(manifest_path.read_text(encoding="utf-8"))
        saved["sequences"][0]["steps"][0]["slug"] = "01_collect"
        manifest_path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8", newline="\n")
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("sequences/collect/01_collect/CONTEXT.md has the wrong sequence slug", report)
        saved["sequences"][0]["steps"][0]["slug"] = "collect"
        saved["sequences"][0]["steps"].append(
            {
                "order": "04",
                "slug": "gone",
                "path": "sequences/collect/04_gone/CONTEXT.md",
                "sha256": "a" * 64,
            }
        )
        manifest_path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8", newline="\n")
        report, ok = walk_test.walk(self.out)
        self.assertFalse(ok)
        self.assertIn("sequences/collect/04_gone/CONTEXT.md is missing", report)
        self.assertIn("is not in the manifest files", report)


if __name__ == "__main__":
    unittest.main()
