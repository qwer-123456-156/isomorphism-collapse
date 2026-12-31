# T6 运行记录

**日期：** 2026-12-31。  
**冻结：** 2026-12-31T07:46:56Z 协议冻结（`PROTOCOL_20261231.md` SHA-256 `9f28f6af3553cc68fe02267b5bafd9ec830909745bfbe1dd5322c6d595d1ed86`）；之后才产生 D1/D2 结果文件。

## 执行顺序

1. 协议写入并计算 SHA-256；冻结时本目录只有协议文件；没有结果文件。
2. 运行 D1：`run_d1.py` → `D1_baselines.csv`、`D1_choices.csv`、`D1_summary.json`、`D1.md`。成功；选择器 B1/coverage/precision 与冻结 `summary_metrics.json` 逐项一致。
3. 运行 D2（第一次实现运行）：因我们新写的 `run_d2.py` 中路径保护检查在 Windows 长路径（`\\?\` 前缀）下误把 ClassEval_10 两个候选的工作目录判为“工作区外”，两个候选被错误记为全 fail；检测到重建标签 1 个不一致后，脚本按协议在切分算术前停止，未产生任何 D2 切分结论。该次错误是**新分析脚本的实现 bug**，不是候选/测试或旧数据问题。
4. 修复新脚本的路径检查（不修改协议、不修改旧文件），重新完整运行 D2；257/257 候选的 public/private 重建标签全部与冻结一致；1 个候选（ClassEval_39 candidate_index=1，no_runner_marker）按预注册走逐方法独立 fallback，所有方法 fail；随后才计算随机切分与理论预期。
5. 运行 `validate_t6.py`：23/23 checks passed。
6. 与 handoff 的旧文件 manifest 对比：1175/1175 旧文件哈希未变；协议/输入哈希未变。没有调用任何模型/嵌入 API。

## 结果

- D1：V4-Pro B1=59.53%，`always_kimi`/`always_qwen` 同为 59.53%，触发预注册 1pp 判据；Flash B1=61.35%，未触发；整体“选择器超出平凡启发式”主张未获支持（按协议）。
- D2：逐方法重建 0 标签不一致；四个 p 的候选级观测均值都在超几何正态近似 95% 预测区间内；判定“与测试抽样算术解释相容”（不是唯一原因证明）。
- 自动化产物：[T6_VALIDATION.json](T6_VALIDATION.json)。

## 说明

- D2 第一次失败的中间文件 `D2_method_outcomes.json` 已被成功运行的最终文件覆盖；失败运行没有用于任何结论。
- `workdirs/` 为运行期测试目录；不纳入证据清单，但可复现时由脚本重建。
- 本记录只说明执行过程；是否相信结论看协议、源数据和 [README.md](README.md) 的边界。
