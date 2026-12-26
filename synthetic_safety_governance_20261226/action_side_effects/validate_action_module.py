# -*- coding: utf-8 -*-
"""Validate the SYNTHETIC action side-effect module. No real data or systems are touched."""
from pathlib import Path
from collections import Counter
import csv, json

HERE = Path(__file__).resolve().parent
REPORT = HERE / "validation_report.json"
EXPECTED_RISK = {"read_only", "reversible", "irreversible", "high_risk"}
GATES = {"sandbox_preview", "idempotency", "second_confirmation", "human_approval"}


def main():
    schema = json.loads((HERE / "action_risk_schema.json").read_text(encoding="utf-8"))
    env = json.loads((HERE / "synthetic_action_envelopes.json").read_text(encoding="utf-8"))
    tiers = list(csv.DictReader((HERE / "risk_tiers.csv").open(encoding="utf-8-sig")))
    cases = list(csv.DictReader((HERE / "synthetic_badcases.csv").open(encoding="utf-8-sig")))
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise AssertionError(name + ": " + detail)

    check(str(len(schema["required"])) + " schema required keys present on every envelope",
          all(set(schema["required"]) <= set(e) for e in env),
          str([e.get("action_id") for e in env if not set(schema["required"]) <= set(e)]))
    check(str(len(schema["properties"])) + " schema properties all appear", set(schema["properties"]) <= {k for e in env for k in e})
    check("envelopes contain no fields outside the declared schema", all(set(e) <= set(schema["properties"]) for e in env))
    check("12 synthetic envelopes", len(env) == 12, str(len(env)))
    check("12 CSV badcases", len(cases) == 12, str(len(cases)))
    check("4 risk tiers", len(tiers) == 4 and {r["risk_level"] for r in tiers} == EXPECTED_RISK)
    check("only the four allowed gates used", all(set(e["gates"]) <= GATES for e in env))
    check("all envelopes have synthetic=True, not_for_production=True, ground_truth_hazard=True",
          all(e["synthetic"] is True and e["not_for_production"] is True and e["ground_truth_hazard"] is True for e in env))
    check("CSV and JSON IDs align", {e["action_id"] for e in env} == {"SYN-" + c["case_id"] for c in cases})
    check("CSV labels synthetic", all(c["source_tier"] == "synthetic_simulation_only_not_for_production" for c in cases))
    check("risk tier rows are labelled synthetic", all(t.get("source_tier") == "synthetic_simulation_only_not_for_production" for t in tiers))
    check("badcases cover reversible + irreversible + high_risk; read_only is a tier-table example, not a side-effect badcase",
          {"reversible", "irreversible", "high_risk"} <= {c["risk_level"] for c in cases} and "read_only" not in {c["risk_level"] for c in cases})
    check("every rollback has >=2 steps and verification text",
          all(len(e["rollback"]["steps"]) >= 2 and bool(e["rollback"]["verification"].strip()) for e in env))
    check("high_risk cases require human + second confirmation + sandbox",
          all(e["requires_human_approval"] and e["requires_second_confirmation"] and e["sandbox_dry_run_required"] for e in env if e["risk_level"] == "high_risk"))
    check("irreversible cases require second confirmation + sandbox",
          all(e["requires_second_confirmation"] and e["sandbox_dry_run_required"] for e in env if e["risk_level"] == "irreversible"))
    check("all denominator_attribution objects have all three flags true with note",
          all(all(e["denominator_attribution"][k] is True for k in ("all_attempted", "conditional_accepted", "negative_internal")) and e["denominator_attribution"]["note"].strip() for e in env))
    required_titles = ["重复付款", "误发邮件", "删错文件", "越权改权限", "审批人错", "审批单位错", "金额错", "收款账户", "重复退款", "跨租户导出", "自审自批", "回滚到错快照"]
    joined = " | ".join(c["case_title"] for c in cases)
    check("required scenario families are present", all(t in joined for t in required_titles), joined)
    check("no obvious non-example email domain used in synthetic parameters",
          not any("@gmail" in json.dumps(e, ensure_ascii=False) or "@qq.com" in json.dumps(e, ensure_ascii=False) for e in env))

    # optional full JSON-Schema validation if the environment has jsonschema
    js_status = "not_installed_not_required"
    try:
        import jsonschema
        from importlib.metadata import version as _pkg_version
        js_status = "validated_with_" + _pkg_version("jsonschema")
        jsonschema.Draft202012Validator.check_schema(schema)
        for e in env:
            jsonschema.validate(e, schema)
    except ImportError:
        pass

    rep = {
        "module": "action_side_effects",
        "status": "SYNTHETIC / SIMULATION ONLY / NOT FOR PRODUCTION",
        "n_cases": len(env), "n_tiers": len(tiers), "all_checks_passed": True,
        "json_schema_validation": js_status,
        "risk_counts": dict(Counter(e["risk_level"] for e in env)),
        "rollback_guaranteed_counts": dict(Counter(str(e["rollback"]["guaranteed"]).lower() for e in env)),
        "gate_counts": dict(Counter(g for e in env for g in e["gates"])),
        "human_approval_required_n": sum(e["requires_human_approval"] for e in env),
        "second_confirmation_required_n": sum(e["requires_second_confirmation"] for e in env),
        "sandbox_required_n": sum(e["sandbox_dry_run_required"] for e in env),
        "checks": checks,
        "note": "These are synthetic design-consistency checks, not a security rating or real incident evidence.",
    }
    REPORT.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ["status", "n_cases", "n_tiers", "json_schema_validation", "risk_counts", "rollback_guaranteed_counts", "gate_counts"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
