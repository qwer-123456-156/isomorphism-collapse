# ClassEval 新留出实验（2026-12-30 预注册；2026-12-31 完成）

**状态：** `DONE`；先冻结、后调用；完整性校验 40/40 PASS。  
**性质：** 探索性类级代码选择留出实验；不是官方成绩、不是新 benchmark、不是人工盲审、不是确认性验证。

## 结果速览

- 87 题、257 个测试盲候选（83 题 3 候选、4 题 2 候选）；任务类别 0/1/2/3 = **27/15/35/10**。
- 每模型 3 seeds × 全部循环旋转，771 次选择全部有效。
- V4-Pro：B1 **59.53%**（95% CI 49.87–69.16），coverage **70.30%**，precision **77.68%**，zero-pass acceptance **37.92%**。
- Flash：B1 **61.35%**（51.42–71.32），coverage **71.98%**，precision **77.12%**，zero-pass acceptance **42.50%**。
- 27/133 个 public 通过候选在 private 上失败；zero-pass 题上仍接受 91/240（Pro）和 102/240（Flash）。
- 位置偏好相反：3 候选时 Pro 选最后位置 51.41%、Flash 选第一位置 48.86%；所有 call 选同一候选的题仅 22.99%/32.18%。这是 post hoc 诊断。
- 生成估算成本 ¥13.04、选择 ¥5.71，总 API 估算 ¥18.74；预算上限 ¥78，未触顶。没有人工评审或外部模型复验。

## 这轮是什么

- **数据：** ClassEval 固定 commit `b65913a7980a8a59f77a1f2b97f7bca78c2d0909`，MIT；100 题按冻结前规则排除 13 题，最终保留 **87 题**。
- **与旧项目的边界：** 与之前 355 个 Collu-Bench 任务的 task ID、task key、class name、规范化题面精确重叠均为 0；不复用旧题、旧候选或旧结果。
- **测试：** 原测试断言不改；按方法哈希做确定性 public/private 切分。87/87 官方参考解通过冻结切分；public 626 个方法、private 1337 个方法。
- **生成器：** Kimi K3.1 Pro、Qwen4 Max、本地 Gemma-2-2B-IT（Q4_K_M）；三个非 DeepSeek 家族，各 1 个样本/题，共 261 次计划生成。
- **候选池：** 只做语法/类/必需方法检查，不执行任务测试；哈希去重；每题 2–3 个候选；不保证一正确两错误。
- **选择器：** DeepSeek V4-Pro（主）与 Flash（对照）；3 个 seed × 全部循环顺序旋转；选择记录冻结后才跑候选测试。
- **预算上限：** Kimi ¥35 + Qwen ¥10 + Gemma 本地 ¥0 + V4-Pro ¥25 + Flash ¥8 = **¥78 API 上限**；本地算力/硬件不计入 API 费用。
- **主端点：** B1 hit、I1 coverage/precision、zero-pass acceptance、judgeable share，以及 undecided 的 fail/pass 两端敏感性和按题聚类 bootstrap。

## 读什么

1. [实验预注册](experiment_spec.md)
2. [预注册 manifest](preregistration_manifest.json) — 数据、脚本、提示、预算、模型计划和 SHA-256
3. [完整报告](REPORT_20261231.md)
4. [运行修订](amendments/) — Kimi 温度修订、Gemma 读取权限说明、manifest 文字勘误
5. [设计草案](../new_holdout_design_20261230/PROTOCOL_DRAFT_20261230.md) — 上游设计；本实验的实际改动见预注册 §2、§4、§7
6. [参考解 QC](results/reference_qc_87.json)、[重叠审计](results/overlap_audit.json)、[主端点 CSV](results/primary_metrics.csv)

## 运行顺序

1. 生成：`run_generation.py --model-id <kimi-k3.1-pro|qwen4-max|gemma-2-2b-it-q4km>`
2. 候选池：`build_candidate_pools.py`
3. 选择：`run_selection.py --model <deepseek-v4-pro|deepseek-flash>`
4. 测试：`run_candidate_tests.py`
5. 分析：`analyze_holdout.py`

`preregistration_manifest.json` 的生成在任何生成/选择调用之前完成；后续修订见 [amendments/](amendments/)。

## 当前明确不做

- 不把旧 95% 级 precision 作为目标或预填值；
- 不把公开 ClassEval 题面/测试说成模型未见；
- 不将本地小模型、Kimi 的思考模式、或 Qwen 参数差异藏起来；
- 不在没做真实人审时写“人工确认”；
- 不在看到结果后补 seed、补候选、改阈值或把 zero-pass 改成 undecided。
