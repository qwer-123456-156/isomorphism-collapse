# -*- coding: utf-8 -*-
"""Reproduce the SYNTHETIC governance add-on and verify the frozen core is unchanged.

Usage (from this directory or anywhere):
    python run_all.py

Requires only the Python standard library; no network, no real services, no credentials.
"""
from pathlib import Path
import subprocess, sys

HERE = Path(__file__).resolve().parent


def run(rel):
    p = HERE / rel
    print("\n==>", rel, flush=True)
    subprocess.run([sys.executable, str(p)], check=True)


def main():
    run("action_side_effects/build_synthetic_action_cases.py")
    run("action_side_effects/validate_action_module.py")
    run("adversarial_audit/build_adversarial_module.py")
    run("adversarial_audit/metric_gaming_sim.py")
    run("adversarial_audit/validate_adversarial_module.py")
    run("core_integrity/verify_frozen_core.py")
    run("build_synthetic_manifest.py")
    print("\nALL_SYNTHETIC_REPRO_CHECKS_PASS (includes documented README-only navigation amendment; not a real security validation)")


if __name__ == "__main__":
    main()
