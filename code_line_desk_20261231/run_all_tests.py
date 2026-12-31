# -*- coding: utf-8 -*-
"""Run frozen tests for one candidate (all methods or one method) and emit outcomes.

This module is executed in an isolated subprocess (python -I -B) from the T6
directory. It reads the candidate+test file produced for that run only; it does
not modify any old repository file.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest

MARKER = "__T6_RESULT__"


class RecordingResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.outcomes: dict[str, str] = {}

    def key(self, test):
        return f"{test.__class__.__name__}.{test._testMethodName}"

    def startTest(self, test):
        super().startTest(test)
        self.outcomes.setdefault(self.key(test), "running")

    def addSuccess(self, test):
        super().addSuccess(test)
        k = self.key(test)
        if self.outcomes.get(k) != "fail":
            self.outcomes[k] = "pass"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.outcomes[self.key(test)] = "fail"

    def addError(self, test, err):
        super().addError(test, err)
        self.outcomes[self.key(test)] = "fail"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        k = self.key(test)
        if self.outcomes.get(k) != "fail":
            self.outcomes[k] = "skip"

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        k = self.key(test)
        if self.outcomes.get(k) != "fail":
            self.outcomes[k] = "expected_failure"

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.outcomes[self.key(test)] = "fail"

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.outcomes[self.key(test)] = "fail"


def main() -> int:
    candidate_path = sys.argv[1]
    methods = json.loads(sys.argv[2])
    spec = importlib.util.spec_from_file_location("classeval_candidate_under_test", candidate_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot construct import spec")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for class_name, method_name in methods:
        cls = getattr(module, class_name)
        suite.addTest(cls(method_name))
    result = RecordingResult()
    suite.run(result)
    payload = {
        "success": result.wasSuccessful(),
        "tests_run": result.testsRun,
        "outcomes": result.outcomes,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
    }
    print(MARKER + json.dumps(payload, ensure_ascii=True))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
