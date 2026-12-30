# -*- coding: utf-8 -*-
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KITROOT = HERE.parent
sys.path.insert(0, str(KITROOT))

from verifykit.cli import main  # noqa: E402
from verifykit.core import (  # noqa: E402
    KitError,
    analyze_run,
    build_run,
    manifest_tree,
    parse_call_file,
    read_items,
    validate_response_object,
    validate_run,
    write_analysis,
    write_json,
)


def response(verdict: str) -> dict[str, str]:
    if verdict == "violates":
        return {
            "verdict": "violates",
            "failed_requirement": "Must return the stated result.",
            "counterexample": "On a valid input, the code returns something else.",
            "reason": "Concrete behavior conflicts with the stated requirement.",
        }
    if verdict == "satisfies":
        return {"verdict": "satisfies", "failed_requirement": "", "counterexample": "", "reason": "No requirement is violated on allowed inputs."}
    assert verdict == "uncertain"
    return {"verdict": "uncertain", "failed_requirement": "", "counterexample": "", "reason": "The statement does not pin down the intended behavior."}


def items() -> list[dict]:
    return [
        {"item_id": "item_a1", "task_id": "task_a", "problem_statement": "Write add(a, b) that returns a + b for integers.", "candidate_code": "def add(a, b):\n    return a - b\n"},
        {"item_id": "item_a2", "task_id": "task_a", "problem_statement": "Write twice(n) that returns n + n.", "candidate_code": "def twice(n):\n    return n * 3\n"},
        {"item_id": "item_b1", "task_id": "task_b", "problem_statement": "Write is_even(n) that returns True exactly for even integers.", "candidate_code": "def is_even(n):\n    return n % 2 == 1\n"},
        {"item_id": "item_c1", "task_id": "task_c", "problem_statement": "Write identity(x) that returns x unchanged.", "candidate_code": "def identity(x):\n    return x\n"},
    ]


class KitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="verifykit-test-"))
        self.items_path = self.tmp / "items.jsonl"
        self.items_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items()) + "\n", encoding="utf-8")
        self.run = self.tmp / "run"
        self.reviewers = ["alice", "bob", "carol"]
        self.build = build_run(self.items_path, self.run, self.reviewers, seed=7, experiment_name="unit-test")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_all_mock_answers(self) -> None:
        review_jobs = json.loads((self.run / "review_jobs.json").read_text(encoding="utf-8"))
        calls = json.loads((self.run / "call_manifest.json").read_text(encoding="utf-8"))["calls"]
        mapping = {(j["item_id"], j["order"]): j for j in review_jobs["jobs"]}
        for call in calls:
            item = call["item_id"]
            order = call["order"]
            reviewer = call["reviewer"]
            if item in {"item_a1", "item_a2"}:
                verdict = "violates"
            elif item == "item_c1":
                verdict = "satisfies"
            else:
                # Alice disagrees across the two orders; Bob and Carol are stable.
                verdict = "uncertain" if reviewer == "alice" and order == "code_first" else "violates"
            path = self.run / call["output_file"]
            path.parent.mkdir(parents=True, exist_ok=True)
            write_json(path, response(verdict))

    def test_build_layout_and_blinding(self) -> None:
        review_jobs = json.loads((self.run / "review_jobs.json").read_text(encoding="utf-8"))
        manifest = json.loads((self.run / "call_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(review_jobs["jobs"]), 8)
        self.assertEqual(manifest["planned_calls"], 24)
        self.assertEqual(len(list((self.run / "jobs").glob("*.md"))), 8)
        pairs = sorted((j["item_id"], j["order"]) for j in review_jobs["jobs"])
        expected = sorted((i["item_id"], o) for i in items() for o in ("spec_first", "code_first"))
        self.assertEqual(pairs, expected)
        for job in review_jobs["jobs"]:
            text = (self.run / "jobs" / (job["job_token"] + ".md")).read_text(encoding="utf-8")
            self.assertNotIn(job["item_id"], text)
            self.assertNotIn(job["task_id"], text)
            self.assertIn(job["job_token"], (self.run / "review_jobs.json").read_text(encoding="utf-8"))
            self.assertIn("<<<PROBLEM_STATEMENT>>>", text)
            self.assertIn("<<<CANDIDATE_CODE>>>", text)

    def test_build_requires_strict_layout(self) -> None:
        with self.assertRaises(KitError):
            build_run(self.items_path, self.tmp / "bad", ["only-one"])
        with self.assertRaises(KitError):
            build_run(self.items_path, self.run, self.reviewers)
        bad = self.tmp / "dupe.jsonl"
        bad.write_text(json.dumps(items()[0]) + "\n" + json.dumps(items()[0]) + "\n", encoding="utf-8")
        with self.assertRaises(KitError):
            build_run(bad, self.tmp / "dupe-run", self.reviewers)

    def test_single_item_jsonl(self) -> None:
        one = self.tmp / "one.jsonl"
        one.write_text(json.dumps(items()[0], ensure_ascii=False) + "\n", encoding="utf-8")
        self.assertEqual(len(read_items(one)), 1)
        obj = self.tmp / "one.json"
        obj.write_text(json.dumps(items()[0], ensure_ascii=False), encoding="utf-8")
        self.assertEqual(len(read_items(obj)), 1)

    def test_strict_response_schema(self) -> None:
        self.assertTrue(validate_response_object(response("violates"))["valid"])
        self.assertTrue(validate_response_object(response("satisfies"))["valid"])
        self.assertTrue(validate_response_object(response("uncertain"))["valid"])
        cases = [
            {"verdict": "violates", "failed_requirement": "", "counterexample": "x", "reason": "r"},
            {"verdict": "violates", "failed_requirement": "x", "counterexample": "  ", "reason": "r"},
            {"verdict": "satisfies", "failed_requirement": "x", "counterexample": "", "reason": "r"},
            {"verdict": "satisfies", "failed_requirement": "", "counterexample": "", "reason": ""},
            {"verdict": "satisfies", "failed_requirement": "", "counterexample": "", "reason": "r", "extra": "no"},
            {"verdict": "satisfies", "failed_requirement": 0, "counterexample": "", "reason": "r"},
        ]
        for obj in cases:
            self.assertFalse(validate_response_object(obj)["valid"], obj)
        fenced = self.tmp / "fenced.json"
        fenced.write_text("```json\n" + json.dumps(response("satisfies")) + "\n```\n", encoding="utf-8")
        self.assertFalse(parse_call_file(fenced)["valid"])

    def test_end_to_end_analysis(self) -> None:
        self._write_all_mock_answers()
        validation = validate_run(self.run)
        self.assertEqual(validation["planned_calls"], 24)
        self.assertEqual(validation["valid"], 24)
        self.assertEqual(validation["invalid"], 0)
        self.assertEqual(validation["missing_files"], 0)
        analysis = analyze_run(self.run)
        self.assertEqual(analysis["candidate_level"]["category_counts"], {"A": 2, "B": 1, "C": 1})
        self.assertEqual(analysis["task_level"]["category_counts"], {"A": 1, "B": 1, "C": 1})
        by_item = {i["item_id"]: i for i in analysis["items"]}
        self.assertEqual(by_item["item_a1"]["category"], "A")
        self.assertEqual(by_item["item_c1"]["category"], "C")
        self.assertEqual(by_item["item_b1"]["category"], "B")
        self.assertEqual(by_item["item_b1"]["per_reviewer"]["alice"]["item_verdict"], "split")
        self.assertEqual(by_item["item_b1"]["per_reviewer"]["bob"]["item_verdict"], "violates")
        self.assertTrue(all(p["reviewers"] for p in analysis["pairwise_agreement"]))
        intra = {x["reviewer"]: x for x in analysis["intra_reviewer_order"]}
        self.assertEqual(intra["alice"]["paired_items"], 4)
        self.assertEqual(intra["alice"]["same"], 3)
        self.assertEqual(intra["bob"]["same"], 4)
        write_analysis(self.run)
        for name in ["review_analysis.json", "pairwise_agreement.json", "validation.json", "review_items.csv", "review_tasks.csv", "a_counterexamples.json"]:
            self.assertTrue((self.run / name).exists(), name)
        manifest = manifest_tree(self.run)
        self.assertGreater(manifest["file_count"], 10)
        self.assertIn("review_analysis.json", manifest["files_sha256"])

    def test_missing_output_becomes_split_and_B(self) -> None:
        self._write_all_mock_answers()
        # Remove one expected order for one reviewer on item_a1.
        manifest = json.loads((self.run / "call_manifest.json").read_text(encoding="utf-8"))
        victim = next(c for c in manifest["calls"] if c["item_id"] == "item_a1" and c["reviewer"] == "alice" and c["order"] == "code_first")
        (self.run / victim["output_file"]).unlink()
        validation = validate_run(self.run)
        self.assertEqual(validation["missing_files"], 1)
        self.assertEqual(validation["valid"], 23)
        analysis = analyze_run(self.run)
        by_item = {i["item_id"]: i for i in analysis["items"]}
        self.assertEqual(by_item["item_a1"]["category"], "B")
        self.assertEqual(by_item["item_a1"]["per_reviewer"]["alice"]["item_verdict"], "split")

    def test_cli_exit_paths(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["validate", "--run", str(self.run)]), 0)
        self.assertIn('"planned_calls": 24', out.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["analyze", "--run", str(self.tmp / "missing-run")]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
