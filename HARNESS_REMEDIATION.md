# HARNESS remediation report

**Date:** 2026-12-15  
**Scope:** Isomorphism-Collapse (同构约束下的计算复杂度坍缩仿真) workspace  
**Status:** local files updated; remote commit/release, copyright
status, and patent decisions remain manual.

## 1. What was done

| File | Action | Notes |
|---|---|---|
| `LICENSE` | Replaced MIT with AGPL-3.0-or-later | Project/author/year header plus the official GNU AGPL v3 text |
| `LICENSE-DOCS` | Updated | CC BY 4.0 retained; attribution uses `谢佳峻`, 2026 |
| `README.md` | Updated | Project positioning, author/date/version block, cross-dimensional results, limitations, license history, license/ethics section |
| `CITATION.cff` | Updated | Code license changed to AGPL-3.0-or-later; author name filled; license-history note |
| `RELEASE_NOTES.md` | Updated | License history note; code license line changed to AGPL |
| `REPORT.md` | Updated | Qualified the 2,418× synthetic result; softened “足以指导” to a controlled hypothesis |
| `REPORT_V3.md` | Updated | Removed `INTERNAL`; qualified the synthetic q_c=4.16% result and linked it to the real-data q_c≈73% |
| `REPORT_REAL.md` | Updated | Retitled as a pre-experiment report; softened “可观察” to a conditional, non-causal statement |
| `ETHICAL_USE.md` | Added | Non-binding ethical expectations; explicitly not license conditions |
| `EVIDENCE_LEDGER.md` | Added | Dates/version/tag status, manifest instructions, publication records, known gaps |
| `PATENT_COPYRIGHT_NOTICE.md` | Added | Copyright, software-registration, and patent-novelty risk notice |
| `scripts/make_manifest.py` | Added | SHA-256 manifest generator for public source/report/figure files |
| `HARNESS_REMEDIATION.md` | Added | This report |
| `archive/LICENSE-MIT-v0.3.1.txt` | Added | Local backup of the previous MIT license |
| `archive/README-v0.3.1.md` | Added | Local backup of the previous README |
| `archive/RELEASE_NOTES-v0.3.1.md` | Added | Local backup of the previous release notes |

No original code, data, figures, or reports were deleted. No code or data
values were changed.

## 2. Before/after wording

| File | Before | After |
|---|---|---|
| `REPORT.md` | “相差约 **2,418 倍**” | “在本次合成设定、组 A 97.75% 超时/失败条件下相差约 **2,418 倍**；这不是普适加速比” |
| `REPORT.md` | “前者**足以指导**迁移学习、缓存、路由和多智能体系统的架构设计” | “前者只能作为受控仿真中的架构假说，仍需真实系统验证” |
| `REPORT_V3.md` | `INTERNAL / SIMULATION ONLY` | `SIMULATION ONLY` |
| `REPORT_V3.md` | “只需要约 4.2% 的智能体……全局高同构共识才出现” | 明确限定为 1,000 节点、KMeans 20 簇、100% 桥接成功率的合成条件；注明真实数据 q_c≈73%，不可外推 |
| `REPORT_REAL.md` | “真实数据环境下的模型验证报告” | “真实语义嵌入环境下的预实验验证报告” |
| `REPORT_REAL.md` | “V3 的机制在真实数据上仍然‘可观察’” | “在本次 2,000 条样本和 4 主题代理标签下……不是因果结论，也不能外推为真实部署效果” |

### Not found, not invented

The following assertions were **not found** in the current public files and
were not added or “fixed” by fabrication:

- “P=NP 被证明”;
- “2418 倍普适”;
- “4.16% 自动连通全网”;
- “V3 能解决男女对立 / 教育压力 / 国家战略”;
- “自动解放人类”.

Existing `P=NP` mentions are disclaimers and were retained. `REPORT_NOISE.md`
was not changed because no equivalent overclaim was found.

## 3. License decision and caveats

Applied according to the confirmation:

- **Code:** AGPL-3.0-or-later;
- **Documentation/reports:** CC BY 4.0;
- **Ethical restrictions:** separate, non-binding `ETHICAL_USE.md`.

Important:

1. The public `v0.3.1` release was MIT. That grant cannot be revoked for copies
   already distributed; the AGPL applies to the compliance revision and later
   versions.
2. AGPL/CC BY do not contain field-of-use restrictions. A hard ban on
   surveillance, discriminatory decisions, or commercial use would require
   separate license terms and would no longer be standard AGPL/CC BY.
3. The author should choose whether to publish the compliance revision as a
   new version/release (for example `v0.3.2`) rather than silently changing
   the meaning of the old `v0.3.1` release.

## 4. Evidence and tag status

- `scripts/make_manifest.py` exists and writes `manifest.json` plus
  `manifest.json.sha256`.
- Add the final manifest hash to a private record or to the final release
  record; do not claim it was generated before it was.
- The current workspace has no `.git` directory, so no tags were created here.
- `v0.3.1` is the existing public release. `v3-real-validation` is proposed,
  not created.
- Do not create `v1-synthetic` or `v2-contaminated` tags unless the remote
  history actually contains distinct commits for those stages.
- Suggested commands after cloning the real repository and making the final
  commit:

```bash
git tag -a v3-real-validation -m "V3 real-data validation pre-experiment"
git push origin v3-real-validation
```

- Only use `git push origin --tags` if all existing tags are intended to be
  pushed.

## 5. Manual actions still required

1. Author fields are filled with `谢佳峻`; verify that this matches the
   copyright applicant and keep the spelling consistent.
2. Dates are filled as project start `2026-12-11` and first completion
   `2026-12-14` (public v0.3.1 release). Repository and release URLs are
   filled; `private local archive` is used instead of a personal path.
3. Review the license change and `README` wording before committing.
4. Commit locally, push to the real repository, and decide whether to create a
   new release for the compliance revision.
5. Run `python scripts/make_manifest.py`; retain `manifest.json.sha256`.
6. Check the China Copyright Protection Center portal, messages, SMS, and
   email. If real-name review remains pending beyond 5 working days, contact
   the official customer-service channel/work order.
7. Do not write “已获软著” until a certificate or verified approval exists.
8. Consult a registered patent agency promptly. The project has been publicly
   accessible since 2026-12-14; stop publishing new core technical details
   until the patent/novelty question is assessed.
9. Keep a private backup of correspondence, application numbers, and any
   patent-agent advice. Do not put identity documents or phone numbers in the
   public repository.
10. If the repository is renamed, update `CITATION.cff`, `README.md`,
    `EVIDENCE_LEDGER.md`, and release links.

## 6. Verification performed

- Read-only scan of the public Markdown files for the specified overclaim
  terms and for personal service/enlistment references.
- Markdown link check after edits: 27 files checked, 0 missing local targets.
- The AGPL text was written from the official GNU AGPL v3 text fetched from
  `https://www.gnu.org/licenses/agpl-3.0.txt`; no external account was
  connected and no personal data was processed.
- `scripts/make_manifest.py` was run successfully; it generated
  `manifest.json` and `manifest.json.sha256`. Re-run it after any further edit.
- No software copyright status, patent filing, or external platform status
  was verified.
