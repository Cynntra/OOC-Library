from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "ooc.py"
SPEC = importlib.util.spec_from_file_location("ooc_tools", MODULE_PATH)
assert SPEC and SPEC.loader
OOC = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = OOC
SPEC.loader.exec_module(OOC)


class OocToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name) / "library"
        source = Path(__file__).resolve().parents[1] / "library"
        shutil.copytree(source, self.root)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_template_validates_cleanly(self) -> None:
        findings = OOC.collect_findings(self.root)
        self.assertEqual([], findings)

    def test_money_is_required(self) -> None:
        path = self.root / "projects" / "_template" / "modules" / "statistics.json"
        stats = json.loads(path.read_text(encoding="utf-8"))
        stats[0]["name"] = "Supplies"
        path.write_text(json.dumps(stats), encoding="utf-8")
        findings = OOC.collect_findings(self.root)
        self.assertTrue(any("must be named Money" in finding.message for finding in findings))

    def test_character_limit_is_enforced(self) -> None:
        project = self.root / "projects" / "_template"
        path = project / "modules" / "play-guide.md"
        path.write_text("x" * 1001, encoding="utf-8")
        findings = OOC.collect_findings(self.root)
        self.assertTrue(any("limit is 1000" in finding.message for finding in findings))

    def test_index_excludes_template(self) -> None:
        index = OOC.build_index(self.root)
        self.assertEqual([], index["projects"])

    def test_new_project_can_be_indexed(self) -> None:
        args = type(
            "Args",
            (),
            {"library": str(self.root), "slug": "sample-story", "title": "Sample Story", "genre": "FANTASY"},
        )()
        self.assertEqual(0, OOC.command_new(args))
        index = OOC.build_index(self.root)
        self.assertEqual("sample-story", index["projects"][0]["slug"])
        self.assertEqual("Sample Story", index["projects"][0]["title"])


if __name__ == "__main__":
    unittest.main()
