# -*- coding: utf-8 -*-
"""Load candidate+tests as a module and run only the selected unittest methods."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import unittest


def main() -> int:
    candidate_path = pathlib.Path(sys.argv[1])
    selected = json.loads(sys.argv[2])
    spec = importlib.util.spec_from_file_location("classeval_candidate_under_test", candidate_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot construct import spec")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for class_name, method_name in selected:
        cls = getattr(module, class_name)
        suite.addTest(cls(method_name))
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    payload = {
        "success": result.wasSuccessful(),
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "selected_count": len(selected),
    }
    print("__CLASSEVAL_RESULT__" + json.dumps(payload, ensure_ascii=False))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())

