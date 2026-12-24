# V1 多种子对照：浏览器现场推演 vs 原 Python 脚本

**时间：** 2026-12-16。**性质：** 用原 `run_v1_interface_sim.py` 的函数只读重跑；不修改存档、不新增实验事实、不读取真实短视频数据。

## 设计

- 完整 64 个参数组：N∈{16,32,64,192} × h∈{.50,.80,.95,.99} × noise∈{0,.05} × pseudo∈{0,.05}。每组 R=64 个 N 节点复制，k=4，默认成本常数。
- 40 个独立 seed 索引 `k=0..39`：Python `base=20261216+100000*k`，生成节点 seed=`base+group_index`，方法 seed=`base+1000+group_index`；浏览器 `p.seed=base+group_index`（挑战流为 p.seed+1003）。两边 PRNG 不同，因此比较的是**经验分布**，不是逐样本配对。
- 共 2,560 次「组 × seed」运行、每方法 5,120 个方法单元；每个方法单元有停止规则，停止后的 attempted 等是实际记录值。
- 随机差异度量：对每个组×指标，比较浏览器与原脚本的 40-seed 均值；`z_mean_diff = (mean_js−mean_py)/sqrt(sd_py²/40+sd_js²/40)`。这是描述性 z，不声称做了多重比较校正。

## 结果

### brute_force

- 停止原因计数：Python `{'None': 2000, 'single_timeout_gt_60s': 560}`；浏览器 `{'None': 2000, 'single_timeout_gt_60s': 560}` —— 完全一致。
- 累计 attempted：原脚本 6,244,784；浏览器 6,249,972。
- 累计 accepted：原脚本 6,088,062；浏览器 6,092,638。
- 重算累计 false accepts：原脚本 0；浏览器 0；FAR 0.00000000 vs 0.00000000。
- stochastic-scale 对照 146 项：平均 z=-0.010，中位 z=-0.182，|z|>2 的项 9 个，最大 |z|=2.62（未做多重比较校正）。
- 无噪声组的模型时间/调用均值相对差最大为 2.29e-13（浮点误差量级）。

### verifier_challenge

- 停止原因计数：Python `{'None': 2554, 'false_accept_rate_gt_5pct': 6}`；浏览器 `{'None': 2554, 'false_accept_rate_gt_5pct': 6}` —— 完全一致。
- 累计 attempted：原脚本 12,414,188；浏览器 12,419,248。
- 累计 accepted：原脚本 12,134,947；浏览器 12,138,776。
- 重算累计 false accepts：原脚本 127,101；浏览器 127,294；FAR 0.01023837 vs 0.01024973。
- stochastic-scale 对照 298 项：平均 z=+0.046，中位 z=+0.042，|z|>2 的项 19 个，最大 |z|=3.96（未做多重比较校正）。
- 无噪声组的模型时间/调用均值相对差最大为 3.08e-13（浮点误差量级）。

### 最大单点差异的解释

最大单点 z 出现在 N=192, h=0.5, noise=0.05, pseudo=0.0 的 `accepted`：原脚本 12191.88±8.57，浏览器 12184.77±7.43，z=-3.96。这是 444 个 stochastic-scale 比较中的一个；绝对差约 7.1。在没有多重比较校正、而且运行种子不完全配对的情况下，不能据此宣称存在系统偏差，但它是下一步要增大种子数复核的边界项。

## 判断

- **实现层面未发现系统性偏差证据。** 停止原因模式完全一致；总尝试次数/接受数和 FAR 的差异远小于百分之一；所有无噪声时间/调用均值到浮点误差量级一致；随机量的均值差分布大致以 0 为中心。
- 这是一次**内部实现校准**，不是新的实证，更不是对 V1 成本假设的现实验证。V1 的指数成本公式、合成数据、合成时钟仍然是假设。
- 浏览器与原脚本使用不同 PRNG，**不能**把同数值 seed 的结果当成逐样本一致；同种子编号只用于组织独立重复。
- 校准未覆盖 R=128 等更大规模、极端高级参数或所有可能的输入域；仅覆盖原 64 组参数、默认常数、R=64、k=4。

## 文件

- `v1_interface_sim/analyze_multiseed_calibration.py`：原脚本 40 seed 重跑（只读调用原函数）。
- `v1_interface_sim/compare_multiseed_calibration.py`：汇总对照并写本报告及 `v1_multiseed_summary.json`。
- `v1_interface_sim/analysis/v1_multiseed_original.json`、`v1_multiseed_browser.json`：逐 seed/组的指标记录（各约 3MB，勿手工改）。

