import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/programmatic-music/scripts"))
import phrase_audit as audit


A = {"section": "A", "onsets": [0, 1.5, 2], "pitches": [60, 64, 62], "span": 4}
B = {"section": "B", "onsets": [0, 0.75, 1], "pitches": [65, 69, 67], "span": 2}
REST = {"onsets": [], "span": 2}
DRUM = {"onsets": A["onsets"], "span": 4}


def run_audit(*streams):
    stdout = io.StringIO()
    files = [f"take{i}.json" for i in range(1, len(streams) + 1)]
    with patch.object(sys, "argv", ["phrase_audit.py", *files]), redirect_stdout(stdout):
        with patch.object(Path, "read_text", side_effect=[json.dumps(s) for s in streams]):
            audit.main()
    return stdout.getvalue()


class PhraseAuditTest(unittest.TestCase):
    def test_transposition_and_tempo_preserve_pattern(self):
        a, b = audit.phrase(A, 1), audit.phrase(B, 2)
        for key in audit.MEASURES:
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["Rhythm"], (0, 0.375, 0.5))
        self.assertEqual(a["Intervals"], (4, -2))
        self.assertEqual(a["Contour"], "UD")

    def test_leading_gap_and_final_space_matter(self):
        original = audit.phrase(A, 1)
        for changed in (dict(A, span=5), dict(A, onsets=[0.5, 2, 2.5])):
            result = audit.phrase(changed, 2)
            self.assertNotEqual(result["Rhythm"], original["Rhythm"])
            self.assertEqual(result["Intervals"], original["Intervals"])

    def test_span_runs_are_independent_of_attack_count_and_local_to_each_file(self):
        individual, shared = run_audit([A, B, REST], [A]).split("Across 2 files")
        span = next(line for line in individual.splitlines() if line.strip().startswith("Span"))
        self.assertIn("run of 2 from #2 (B)", span)
        self.assertNotIn("Span", shared)

    def test_contour_and_intervals_distinguish_different_changes(self):
        result = audit.phrase(dict(A, pitches=[49.5, 50, 49]), 1)
        self.assertEqual(result["Contour"], "UD")
        self.assertEqual(result["Intervals"], (0.5, -1))
        self.assertEqual(audit.phrase(dict(A, pitches=[62, 62, 63]), 1)["Contour"], "=U")

    def test_rests_percussion_and_single_notes_break_pitch_runs(self):
        for gap in (REST, dict(REST, pitches=[]), DRUM, {"onsets": [0], "pitches": [60], "span": 1}):
            output = run_audit([A, gap, B])
            intervals = next(line for line in output.splitlines() if line.strip().startswith("Intervals"))
            self.assertIn("[4 -2] × 2", intervals)
            self.assertNotIn("run", intervals)
        self.assertIn("rests 2", run_audit([REST, dict(REST, pitches=[])]))
        self.assertNotIn("Intervals", run_audit([DRUM, REST, DRUM]))

    def test_cycles_and_runs_include_only_consecutive_complete_instances(self):
        self.assertEqual(audit.longest_run(["a", "a", None, "a"]), (2, 0))
        self.assertEqual(audit.longest_cycle("xababaab"), (4, 2, 1))
        self.assertEqual(audit.longest_cycle("xabcabcabc"), (9, 3, 1))
        self.assertEqual(audit.longest_cycle("ab" * 8), (16, 2, 0))
        for values in ("a" * 30, "abcdefghi" * 2, ["a", None] * 3):
            self.assertEqual(audit.longest_cycle(values), (0, 0, 0))

    def test_report_identifies_shared_patterns_and_keeps_runs_separate(self):
        output = run_audit([A, REST, B, REST], [B, A], [DRUM])
        individual, shared = output.split("Across 3 files")
        self.assertIn("cycle of 2 phrases × 2 from #1 (A)", individual)
        self.assertIn("run of 2 from #1 (B)", individual)
        self.assertIn("[0 0.375 0.5] in 3 files", shared)
        self.assertIn("[0 0.375 0.5] + [4 -2] in 2 files at [1] #1 (A), [2] #1 (B)", shared)
        self.assertNotIn("run", shared)

    def test_silence_is_separate_from_shared_music(self):
        shared = run_audit([REST, A], [REST, B]).split("Across 2 files")[1]
        self.assertIn("Full rests in 2 files", shared)
        self.assertIn("1 shared pattern | [0 0.375 0.5] + [4 -2]", shared)
        self.assertNotIn("2 shared patterns", shared)

    def test_errors_name_the_file_and_phrase(self):
        bad_items = [None, "A", {}, dict(A, section=17)]
        for field, invalid in {
            "span": [0, -1, True, "4", float("inf"), float("nan")],
            "onsets": [None, "0", [-1], [4], [0, 0], [1, 0], [True], [float("nan")]],
            "pitches": [None, "abc", [], [60, "x", 67], [60, True, 67], [60, float("inf"), 67]],
        }.items():
            bad_items.extend(dict(A, **{field: x}) for x in invalid)
        for invalid in bad_items:
            with self.subTest(invalid=invalid), redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as error:
                    run_audit([A, invalid])
                self.assertEqual(error.exception.code, 2)
                self.assertIn("take1.json — phrase 2", stderr.getvalue())

    def test_requires_a_json_array(self):
        with redirect_stderr(io.StringIO()) as stderr, self.assertRaises(SystemExit):
            run_audit(A)
        self.assertIn("expected an array", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
