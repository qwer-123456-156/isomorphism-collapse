# T6 Code-Line Desk Analysis (D1/D2)

**状态：** DONE · post hoc desk analysis（零新增 API、不修改旧文件、非确认性）。  
**时间：** 2026-12-31。  
**预注册：** [PROTOCOL_20261231.md](PROTOCOL_20261231.md)（SHA-256 `9f28f6af3553cc68fe02267b5bafd9ec830909745bfbe1dd5322c6d595d1ed86`），见 [T6_FREEZE_LOG.md](T6_FREEZE_LOG.md)。  
**动机：** 原项目要防止把“相似、通过了一部分测试、被再次确认”误当验证；在收口交接前，用两个最便宜的平凡反证检查已有叙事是否过度：选择器是否只是平凡启发式水平，以及 gate leak 是否主要是测试切分的算术效应。

## 结果速览

### D1：平凡启发式基线

- 数据：ClassEval 87 题、257 候选、每选择器 771 条冻结选择记录；两个选择器呈现顺序完全相同（已核验）。
- **V4-Pro**：B1=459/771=**59.53%**；`always_kimi` 与 `always_qwen` 的 B1 也都是 459/771=59.53%，在预注册 1pp 判据内；按协议，**V4-Pro 撤回“选择器具备超出平凡启发式的能力”**。
- **Flash**：B1=473/771=**61.35%**；五个平凡启发式中最高的是 `always_kimi`/`always_qwen` 459/771，低于 Flash 1.82pp，未触发该判据；但整体主张仍因 V4-Pro 触发而**未获支持**。
- 其余基线：`always_gemma` 117/771=15.18%，`always_first` 345/771=44.75%，`always_longest_code` 369/771=47.86%。one-pass 15 题：V4-Pro 69/135=51.11%、Flash 77/135=57.04%，`always_kimi`/`always_qwen` 63/135=46.67%。
- `always_kimi` 与 `always_qwen` 逐题选择在 86/87 题不同，但汇总 B1/coverage/precision 恰好相同（已核对，不是脚本复用同一选择）。
- 详见 [D1.md](D1.md)、[D1_baselines.csv](D1_baselines.csv)、[D1_choices.csv](D1_choices.csv)、[D1_summary.json](D1_summary.json)。

### D2：切分算术 vs 门机制

- 逐方法重跑：257 候选 × 所属测试 = **5,809** 个单元；主定义用于每候选一次完整测试套件子进程；1 个候选（`ClassEval_39` candidate_index=1，导入失败/no_runner_marker）按预注册走逐方法独立 fallback，全部方法 fail。
- 用逐方法状态重建冻结 public/private 标签：**257/257 候选两侧完全一致**，不一致 0；与 `candidate_labels.csv` 一致后才进入切分算术。
- 20 个预注册随机切分种子（20270106–20270125）、4 个 public 比例 p；候选级泄漏率（分母 257）全部落在超几何 95% 预测区间内：

| p | 观测均值 | 理论预期 | 95% 预测区间 | 判定 |
|---|---:|---:|---:|---|
| 0.25 | 15.66% | 16.21% | 15.32–17.10% | 在区间内 |
| 1/3 | 12.53% | 12.68% | 11.82–13.53% | 在区间内 |
| 0.5 | 7.61% | 7.74% | 6.99–8.49% | 在区间内 |
| 2/3 | 4.40% | 4.74% | 4.09–5.39% | 在区间内 |

- **D2 判定：** 本次数据与“gate leak 主要由测试抽样算术解释”**相容**；这是描述性相容检查，**不证明**测试抽样算术是唯一原因。
- 冻结原 hash 切分参考：候选级 27/257=10.51%；选后尝试级 V4-Pro 121/771、Flash 127/771。它是单个确定性切分的参考，不是 20 个随机 seed 之一，不直接与 20-seed 均值区间比较。
- 详见 [D2.md](D2.md)、[D2_summary.json](D2_summary.json)、[D2_split_metrics.csv](D2_split_metrics.csv)、[D2_method_outcomes.json](D2_method_outcomes.json)。

## 其他文件

- 脚本：`common_t6.py`、`run_all_tests.py`、`run_d1.py`、`run_d2.py`、`validate_t6.py`
- 自动校验：[T6_VALIDATION.json](T6_VALIDATION.json) — 23/23 项通过（协议/输入哈希、旧文件 1175 未改、D1/D2 重算）
- 运行记录：[T6_RUN_LOG.md](T6_RUN_LOG.md)
- 文件哈希清单：[T6_FILES_SHA256_MANIFEST.csv](T6_FILES_SHA256_MANIFEST.csv)
- `workdirs/`：D2 运行期临时测试工作目录，不纳入证据哈希清单；可由脚本在新目录重跑重建。

## 边界

- 这是 post hoc desk analysis，不是新的确认性实验；没有调用模型/嵌入 API；没有修改 `bf9dbcfc` 的旧文件。
- D1 的结论只是“这些平凡启发式在 B1 上追平了 V4-Pro / 未追平 Flash”；不能反过来证明所有简单策略或所有模型；也不能证明选择器可靠或泛化。
- D2 的“相容”不等于“证明算术是唯一原因”；测试方法之间若有顺序/状态依赖，逐方法重建的定义仍有局限（我们已用冻结标签重建做了一致性检查）。
- 没有外部人审、没有外部复现；不要把这些结果写成已确认结论。
