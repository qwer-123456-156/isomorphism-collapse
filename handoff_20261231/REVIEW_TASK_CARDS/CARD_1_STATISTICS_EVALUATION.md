# 挑错卡 1：统计 / 评测

**材料：** `classeval_fresh_holdout_20261230/REPORT_20261231.md`、`results/primary_metrics.csv`、`results/candidate_labels.csv`；分母定义见 `experiment_spec.md`。  
**回答：** 每题只答 `是 / 否 / 无法判断` + 一句理由。

1. 把 ClassEval 的 I1 precision（77.68% / 77.12%）当作“全部 771 次尝试的正确率”是否成立？
2. 在 27 道零通过题上仍有 37.92%/42.50% 的尝试被 visible 门接受；这组数字能否支持“visible 门本身足以作为最终正确性验收标准”？
3. 27/133 个 public 通过候选在 private 失败，是否支持“public 通过不是正确性充分证据”这一较窄结论（仅限于本数据与冻结切分）？
