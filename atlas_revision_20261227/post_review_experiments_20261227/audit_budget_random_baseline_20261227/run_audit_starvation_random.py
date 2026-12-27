# -*- coding: utf-8 -*-
"""Post-hoc random-audit baseline for the V3 review-budget tables (2026-12-27).

Uses ONLY the existing aggregate per-seed tables (does not alter old results).
Null: given each seed's accepted_n, k_audited, and type-level FP counts, randomly
sample k accepted pairs uniformly without replacement. Because the six type FP
counts partition total_fp (verified), category counts are
[tp=accepted_n-total_fp, fp_type1..6]. Draws: numpy multivariate_hypergeometric.

This is a post-hoc aggregate-level simulation, not a new empirical experiment;
it cannot recreate the candidate-level sampling of the original rule.
"""
from pathlib import Path
import json, csv, hashlib
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
SOURCES = {
 "original21": ROOT / "v3_external_validations_20261226/v3_audit_improvement_20261226/results/v3_review_budget_by_seed_20261226.csv",
 "followup20": ROOT / "v3_external_validations_20261226/v3_audit_improvement_20261226/results/followup_new_review_budget_by_seed_20261226.csv",
}
REPS = 20000
SEED = 20261227


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def load(path):
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    cols = list(rows[0])
    types = [k[:-3] for k in cols if k.endswith("_fp") and k not in ("total_fp", "audited_fp")]
    return rows, types


def read_group(path):
    rows, types = load(path)
    # Reproducibility / cleanliness guards: categories must partition the accepted pairs.
    for r in rows:
        n, k = int(r["accepted_n"]), int(r["k_audited"])
        if n < 0 or k < 0 or k > n: raise ValueError(("bad n/k", r))
        if sum(int(r[t + "_fp"]) for t in types) != int(r["total_fp"]): raise ValueError(("fp partition", r))
        if int(r["total_fp"]) > n: raise ValueError(("fp>n", r))
    return rows, types


def stats_from_pooled(caught, fp):
    overall = caught.sum() / fp.sum()
    D = {t: caught[j] / fp[j] for j, t in enumerate(fp.index) if fp[j] > 0}
    return overall, min(D.values()), min(D, key=D.get), sum(v < .0 for v in D.values())  # placeholder count overwritten below


def main():
    rng = np.random.default_rng(SEED)
    out = {"date":"2026-12-27","seed":SEED,"reps":REPS,"method":"random uniform sample of accepted pairs without replacement; multivariate hypergeometric on FP type categories",
           "sources":{k:{"path":str(v.relative_to(ROOT)).replace("\\","/"),"sha256":sha(v),"rows":len(load(v)[0])} for k,v in SOURCES.items()},
           "caveat":"post-hoc aggregate-level simulation; not pre-registered; no candidate-level resampling; DP types treat as partition already validated from totals"}
    for group, path in SOURCES.items():
        rows, types = read_group(path)
        budgets = sorted(set(float(r["budget"]) for r in rows)); groupout={}
        for B in budgets:
            rr=[r for r in rows if abs(float(r["budget"])-B)<1e-12]
            fp = np.array([sum(int(r[t+"_fp"]) for r in rr) for t in types], dtype=int)
            n = np.array([int(r["accepted_n"]) for r in rr], dtype=int)
            k = np.array([int(r["k_audited"]) for r in rr], dtype=int)
            caught_obs = np.array([sum(int(r[t+"_audited"]) for r in rr) for t in types], dtype=int)
            total_fp = int(fp.sum())
            obs_overall = float(caught_obs.sum()/total_fp) if total_fp else None
            pos=[j for j in range(len(types)) if fp[j]>0]
            obs_D=[caught_obs[j]/fp[j] for j in pos]
            obs_worst=float(min(obs_D)) if obs_D else None
            obs_worst_type=types[int(np.argmin(obs_D))] if obs_D else None
            obs_types_below_B=sum(x<B for x in obs_D)
            # simulation: one random draw per seed, pool across seeds
            pool=np.zeros(len(types),dtype=np.int64)
            sim_overall=np.zeros(REPS); sim_worst=np.zeros(REPS); sim_types_below=np.zeros(REPS,dtype=np.int16)
            for s in range(len(rr)):
                colors=[int(n[s]-int(rr[s]['total_fp']))]+[int(rr[s][t+'_fp']) for t in types]
                assert sum(colors)==int(n[s]) and min(colors)>=0
                draw=rng.multivariate_hypergeometric(colors,int(k[s]),size=REPS)  # (REPS,7)
                fpdraw=draw[:,1:]
                pool+=fpdraw.sum(axis=0)
                # accumulate by pooling after all seeds; store separately below
                if s==0:
                    all_draws=np.empty((REPS,len(types)),dtype=np.int32); all_draws[:]=fpdraw
                else: all_draws+=fpdraw
            # all_draws is now summed across seeds
            for i in range(REPS):
                sim_overall[i]=all_draws[i].sum()/total_fp if total_fp else np.nan
                dd=[all_draws[i,j]/fp[j] for j in pos]
                sim_worst[i]=min(dd) if dd else np.nan
                sim_types_below[i]=sum(x<B for x in dd)
            def rank(obs,sim): return float((np.sum(sim <= obs)+1)/(REPS+1))
            def upper(obs,sim): return float((np.sum(sim >= obs)+1)/(REPS+1))
            groupout[str(B)]={"n_seeds":len(rr),"accepted_n":int(n.sum()),"k_audited":int(k.sum()),"total_fp":total_fp,
                "observed_overall":obs_overall,"random_overall_mean":float(np.mean(sim_overall)),
                "random_overall_p95_low":float(np.quantile(sim_overall,.025)),"random_overall_p95_high":float(np.quantile(sim_overall,.975)),
                "p_random_overall_at_least_obs":upper(obs_overall,sim_overall),
                "observed_worst_type":obs_worst_type,"observed_worst_D":obs_worst,
                "random_worst_D_mean":float(np.mean(sim_worst)),"random_worst_D_p95_low":float(np.quantile(sim_worst,.025)),"random_worst_D_p95_high":float(np.quantile(sim_worst,.975)),
                "p_random_worst_at_most_obs":rank(obs_worst,sim_worst),
                "observed_n_types_below_B":int(obs_types_below_B),
                "random_n_types_below_B_mean":float(np.mean(sim_types_below)),
                "p_random_types_below_at_least_obs":float((np.sum(sim_types_below>=obs_types_below_B)+1)/(REPS+1)),
                "per_seed_observed_overall_below_B":sum(float(r["overall_audit_recall"])<B for r in rr),
            }
        out[group]=groupout
    (OUT/"audit_starvation_random_baseline_20261227.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    # write compact table
    with (OUT/"audit_starvation_summary_20261227.csv").open("w",encoding="utf-8-sig",newline="") as f:
        cols=["group","budget","observed_overall","random_overall_mean","p_random_overall_at_least_obs","observed_worst_D","observed_worst_type","random_worst_D_mean","random_worst_D_p95_low","random_worst_D_p95_high","p_random_worst_at_most_obs","observed_n_types_below_B","random_n_types_below_B_mean"]
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
        for g in ["original21","followup20"]:
            for B,rec in out[g].items():
                r={"group":g,"budget":B,**{k:rec[k] for k in cols if k not in ("group","budget")}}; w.writerow(r)
    for g in ["original21","followup20"]:
        print("\n",g)
        for B,rec in out[g].items():
            print(B, "overall",round(rec["observed_overall"],4),"rand",round(rec["random_overall_mean"],4),"p>=obs",round(rec["p_random_overall_at_least_obs"],4),
                  "worst",rec["observed_worst_type"],round(rec["observed_worst_D"],4),"randmean",round(rec["random_worst_D_mean"],4),"p<=obs",round(rec["p_random_worst_at_most_obs"],4),
                  "below",rec["observed_n_types_below_B"],"randBelowMean",round(rec["random_n_types_below_B_mean"],2))
if __name__=="__main__": main()
