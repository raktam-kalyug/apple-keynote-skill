"""Cross-platform stdlib unit tests for apple-keynote (no Keynote app required)."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import keynote_helper as kh  # noqa: E402


class TestQuotingAndValidation(unittest.TestCase):
    def test_as_quote_escapes_special_chars(self) -> None:
        raw = 'Line One\nLine Two\tTabbed "Q" \\ B\r'
        quoted = kh.as_quote(raw)
        self.assertIn("linefeed", quoted)
        self.assertIn("tab", quoted)
        self.assertIn(r'\"Q\"', quoted)
        self.assertIn(r"\\", quoted)
        self.assertNotIn("\r", quoted)
        self.assertNotIn("\n", quoted)

    def test_as_quote_empty_string(self) -> None:
        self.assertEqual(kh.as_quote(""), '""')

    def test_hex_to_as_rgb_valid(self) -> None:
        self.assertEqual(kh.hex_to_as_rgb("#000000"), "{0, 0, 0}")
        self.assertEqual(kh.hex_to_as_rgb("#fff"), "{65535, 65535, 65535}")
        self.assertEqual(kh.hex_to_as_rgb([255, 0, 128]), "{65535, 0, 32896}")

    def test_hex_to_as_rgb_rejects_invalid(self) -> None:
        for bad in (
            [-1, 0, 0],
            [256, 0, 0],
            [300, 0, 0],
            [True, 0, 0],
            [1.5, 0, 0],
            [0, 0],
            [0, 0, 0, 0],
            "#ZZZZZZ",
            "#1234",
            "#12345\uff16",
            123,
        ):
            with self.subTest(color=bad), self.assertRaises(ValueError):
                kh.hex_to_as_rgb(bad)

    def test_text_position_after_font_and_rejects_bool_coords(self) -> None:
        lines = kh.emit_element_lines(
            {"type": "text", "text": "Title", "x": 100, "y": 200, "width": 500, "font": "AvenirNext-Bold", "size": 32, "color": "#FFFFFF"},
            "s1",
            1,
        )
        joined = "\n".join(lines)
        self.assertGreater(
            joined.index("set position of el1 to {100, 200}"),
            joined.index("set size of object text of el1 to 32.0"),
        )
        with self.assertRaises(ValueError):
            kh.emit_element_lines({"type": "text", "text": "hi", "x": True, "y": 10}, "s1", 1)
        with self.assertRaises(ValueError):
            kh.emit_element_lines({"type": "text", "text": "hi", "x": 10, "y": 10, "width": True}, "s1", 1)

    def test_validate_chart_data_rejects_injection_and_bad_values(self) -> None:
        for bad in (
            [['(do shell script "id")']],
            [[10], ["1; end tell"]],
            [[True]],
            [[False]],
            [[float("nan")]],
            [[float("inf")]],
            [[float("-inf")]],
            [[1], [2, 3]],
            [],
            [[]],
            "not-a-list",
        ):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                kh.validate_chart_data(bad)

    def test_validate_chart_data_accepts_valid_numbers(self) -> None:
        self.assertEqual(kh.validate_chart_data([[20, 30, 50]]), [[20, 30, 50]])
        self.assertEqual(kh.validate_chart_data([[1.5, -2.5], [3, 4.0]]), [[1.5, -2.5], [3, 4.0]])

    def test_validate_alignment_strict(self) -> None:
        self.assertEqual(kh.validate_alignment("Center", "horizontal"), "center")
        self.assertEqual(kh.validate_alignment("TOP", "vertical"), "top")
        for bad in ("middle", "top", 'center; do shell script "x"'):
            with self.subTest(align=bad), self.assertRaises(ValueError):
                kh.validate_alignment(bad, "horizontal")
        for bad in ("left", "middle"):
            with self.subTest(valign=bad), self.assertRaises(ValueError):
                kh.validate_alignment(bad, "vertical")

    def test_as_finite_float_bounds(self) -> None:
        self.assertEqual(kh.as_finite_float(0.5, "x", min_val=0.0, max_val=1.0), 0.5)
        for bad in (True, "0.5", float("nan"), float("inf"), -0.1, 1.1):
            with self.subTest(val=bad), self.assertRaises(ValueError):
                kh.as_finite_float(bad, "x", min_val=0.0, max_val=1.0)
        with self.assertRaises(ValueError):
            kh.as_finite_float(0, "size", min_val=0.0, exclusive_min=True)


class TestElementAndScriptGeneration(unittest.TestCase):
    def test_no_at_slide_text_corruption(self) -> None:
        sample = "Look at s2 and s20! Meet at s1 and s10."
        for elem in (
            {"type": "text", "text": sample},
            {"type": "shape", "text": sample},
            {"type": "card", "text": sample},
        ):
            for svar in ("s1", "s2"):
                script = "\n".join(kh.emit_element_lines(elem, svar, 1))
                with self.subTest(type=elem["type"], slide=svar):
                    self.assertIn(sample, script)
                    self.assertTrue(script.startswith(f"tell {svar}\n"))
                    self.assertTrue(script.endswith("\nend tell"))

    def test_chart_strict_group_by(self) -> None:
        with self.assertRaises(ValueError):
            kh.emit_element_lines(
                {"type": "chart", "group_by": "invalid", "row_names": ["R"], "column_names": ["C"], "data": [[1]]},
                "s1",
                1,
            )
        script = "\n".join(
            kh.emit_element_lines(
                {"type": "chart", "group_by": "row", "row_names": ["R"], "column_names": ["C"], "data": [[1]]},
                "s1",
                1,
            )
        )
        self.assertIn("group by chart row", script)

    def test_transition_and_font_size_reject_nan_and_negative(self) -> None:
        with self.assertRaises(ValueError):
            kh.emit_transition_lines({"effect": "dissolve", "duration": float("nan")}, "s1")
        with self.assertRaises(ValueError):
            kh.emit_transition_lines({"effect": "dissolve", "delay": -1}, "s1")
        with self.assertRaises(ValueError):
            kh.emit_rich_text_style("object text of el1", {"size": 0})
        with self.assertRaises(ValueError):
            kh.emit_element_lines({"type": "card", "size": float("inf")}, "s1", 1)
        with self.assertRaises(ValueError):
            kh.emit_element_lines({"type": "table", "headers": ["A"], "font_size": -4}, "s1", 1)

    def test_movie_export_rejects_mov_for_presets(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            kh.emit_export_lines("docRef", "movie", "/tmp/out.mov", {"movie_format": "format720p"})
        self.assertIn(".m4v", str(ctx.exception))

        lines = kh.emit_export_lines("docRef", "movie", "/tmp/out.m4v", {"movie_format": "format720p"})
        self.assertIn("QuickTime movie", lines[0])

        prores = kh.emit_export_lines(
            "docRef",
            "movie",
            "/tmp/out.mov",
            {"movie_format": "native size", "movie_codec": "AppleProRes422"},
        )
        self.assertIn("AppleProRes422", prores[0])

    def test_jpeg_compression_validation(self) -> None:
        for bad in (float("nan"), float("inf"), -0.1, 1.5):
            with self.subTest(compression=bad), self.assertRaises(ValueError):
                kh.emit_export_lines("docRef", "jpeg", "/tmp/out", {"compression": bad})

    def test_wrap_doc_guard_closes_on_error(self) -> None:
        lines = kh.wrap_doc_guard(["set docRef to front document"], ["return 1"], close_on_error=True)
        joined = "\n".join(lines)
        self.assertIn("try", joined)
        self.assertIn("on error errMsg number errNum", joined)
        self.assertIn("close docRef saving no", joined)

    def test_run_applescript_cleans_temp_file_on_failure(self) -> None:
        seen_paths = []

        def fake_run(cmd, **_kwargs):
            seen_paths.append(cmd[1])
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="boom")

        with mock.patch.object(kh.subprocess, "run", side_effect=fake_run):
            with self.assertRaises(RuntimeError):
                kh.run_applescript('return "hi"')

        self.assertEqual(len(seen_paths), 1)
        self.assertFalse(os.path.exists(seen_paths[0]))

    def test_edit_accepts_slide_index_and_validates(self) -> None:
        captured = []
        with tempfile.NamedTemporaryFile("w", suffix=".key", delete=False) as fk, \
                tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fj:
            json.dump({"update_slides": [{"slide_index": 2, "layout": "Title", "presenter_notes": "ok"}]}, fj)
            key_p, json_p = fk.name, fj.name
        try:
            with mock.patch.object(kh, "run_applescript", side_effect=lambda s, timeout=120, strip=True: captured.append(s) or ""):
                kh.cmd_edit(argparse.Namespace(file=key_p, spec=json_p, out=None, export_png=None, open=False))
                self.assertIn("set u1 to slide 2 of docRef", captured[-1])
                self.assertIn('set base layout of u1 to', captured[-1])

                for bad_upd in ({"presenter_notes": "missing"}, {"slide_index": 0}, {"slide_index": True}):
                    with open(json_p, "w", encoding="utf-8") as f:
                        json.dump({"update_slides": [bad_upd]}, f)
                    with self.subTest(upd=bad_upd), self.assertRaises(ValueError):
                        kh.cmd_edit(argparse.Namespace(file=key_p, spec=json_p, out=None, export_png=None, open=False))
        finally:
            os.unlink(key_p)
            os.unlink(json_p)

    def test_image_slides_builds_one_slide_per_image(self) -> None:
        captured = []
        with tempfile.NamedTemporaryFile("wb", suffix=".png", delete=False) as f1, \
                tempfile.NamedTemporaryFile("wb", suffix=".png", delete=False) as f2:
            p1, p2 = f1.name, f2.name
        try:
            with mock.patch.object(kh, "run_applescript", side_effect=lambda s, timeout=180, strip=True: captured.append(s) or ""):
                kh.cmd_image_slides(
                    argparse.Namespace(
                        images=[p1, p2],
                        theme="Basic Black",
                        width=1920,
                        height=1080,
                        padding=40,
                        titles=True,
                        title_color="#FFFFFF",
                        out=None,
                        open=False,
                    )
                )
            script = captured[0]
            self.assertNotIn("make image slides", script)
            self.assertEqual(script.count("make new image"), 2)
            self.assertIn("close docRef saving no", script)
        finally:
            os.unlink(p1)
            os.unlink(p2)


class TestCliAndSkillPackage(unittest.TestCase):
    def test_invalid_export_format_returns_json_error(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "keynote_helper.py"), "export", "--file", "x.key", "--format", "docx", "--out", "x.docx"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stderr)
        self.assertEqual(payload["status"], "error")

    def test_export_boolean_optional_flags_registered(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "keynote_helper.py"), "export", "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0)
        for flag in ("--no-skipped-slides", "--no-all-stages", "--no-slide-numbers"):
            self.assertIn(flag, proc.stdout)

    def test_skill_frontmatter_and_relative_links(self) -> None:
        skill_text = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"))
        self.assertIn("name: apple-keynote", skill_text)
        self.assertIn("description:", skill_text)

        links = re.findall(r"\]\((\./[^)]+)\)", skill_text)
        self.assertGreaterEqual(len(links), 3)
        for rel in links:
            target = (REPO_ROOT / rel).resolve()
            with self.subTest(link=rel):
                self.assertTrue(target.exists(), f"Broken link in SKILL.md: {rel}")

    def test_all_example_decks_valid(self) -> None:
        example_files = sorted((REPO_ROOT / "examples").glob("*.json"))
        self.assertGreaterEqual(len(example_files), 4)
        for ex_path in example_files:
            with self.subTest(example=ex_path.name):
                spec = json.loads(ex_path.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(spec["slides"]), 1)
                for idx, slide in enumerate(spec["slides"], start=1):
                    lines = kh.emit_slide_populate(slide, f"s{idx}", idx)
                    self.assertTrue(lines)


if __name__ == "__main__":
    unittest.main()
