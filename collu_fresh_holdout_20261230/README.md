# 全新留出验证 · Collu-Bench shard 4 未用任务（120 题）

**状态：** DONE（预注册后运行；每模型 360 task-runs；测试执行 834/834 状态 ok；无人工盲审）。  
**日期：** 2026-12-30。  
**预注册 commit：** `bb3971cef3c339ccadd5dd8f23058bc6257ed085`。  
**性质：** 探索性小样本留出验证；不是新 benchmark、不是全量、不是官方成绩、不是真实世界正确率。

## 一句话

在**候选构造不看测试、允许 0/1/多个通过候选、visible 只做门控、hidden 只做最终评估**的 120 题上：

- I1 precision：V4-Pro **93.72%**（194/207），Flash **95.05%**（211/222）；
- I1 coverage：V4-Pro **57.50%**（207/360），Flash **61.67%**（222/360）；
- B1 hit：V4-Pro **56.11%**（202/360），Flash **60.28%**（217/360）；随机基线 46.39%；
- **36/120 题没有任何候选通过 hidden，全部是 MBPP**；这些零通过题上仍被接受 6/108 次（5.56%），均错误；
- 3 候选子集（38 题，37 MBPP）比 2 候选子集明显更难：B1 约 48–49%，precision 约 90%。

**这不能证明旧 95.01% / 99.07% 是真实正确率。** 这次出现了 36 道零通过题和 34 道多通过题；旧 160 题被固定构造成"一正确 + 两错误"。旧数字是构造条件下的自动接受 precision，不能外推。

## 设计

- 数据：Collu-Bench shard 4 中排除旧 75 题、旧新分片 160 题后剩下的未用任务；120 题 = 20 HumanEval + 100 MBPP。
- 候选：全部不同的 `model_output` + 一个确定性 `closest_gt` canonical；不按测试结果筛选；82 题为 2 候选，38 题为 3 候选。
- 测试：visible = floor(n/2)，hidden = 其余；visible 只给 I1 门，hidden 才是主标签；full 仅作敏感性。
- 选择器：`deepseek-v4-pro`、`deepseek-flash`；3 个 seed；提示词允许"多个或没有候选满足"，不含测试和标签。两个 seed 数值与上一轮重叠，但任务集不同。
- 无人工盲审、无语义裁定；测试通过只是代理标签。
- 完整性校验：[results/validation_checks.json](results/validation_checks.json) 38/38 通过。

## 事后审计（2026-12-30）

- **36 个零通过题：** 33 题主因是题面/测试缺陷（参数签名 16、函数名 9、返回格式 8），3 题是 hidden 测试过严/边界未定义；**0 题候选生成全错、0 题选择器全错**。canonical 仅 2/36 通过 visible、0/36 通过 hidden。
- **覆盖率分母：** I1 coverage = accepted/全部 360 attempts，零通过题的 108 次 attempt 仍在分母中，错误接受也计入 accepted。57.50%/61.67% 不是“自动接受正确率”；后者是 194/360、211/360。排除零通过题后接受率会升为 79.76%/85.71%。
- **34 个多通过题：** 按 hidden 标签，2/77 个通过候选被 visible 拒绝，top-1 误拒为 6/102、3/102；多通过题错误自动接受为 0。代码复核显示这些“标签误拒”并非都是语义上无争议的正确算法；详见审计。
- **定位：** 精度仍高但覆盖暴露瓶颈；最直接的问题是任务/测试契约质量，不是选择器全面失效，也不是全量 Collu-Bench 成绩。

## 后续敏感性（2026-12-30，post hoc）

- [测试接口/表示归一化敏感性](../collu_interface_normalization_20261230/REPORT_20261230.md)：不改候选、不调用新模型、不重跑选择，只修测试侧函数名/参数/返回表示与三处测试精度边界。仅 API 修复就把零通过 36→13；较宽修复后仅剩 `mbpp/743`（测试自身不一致）未解决。该分析是 post hoc，不替代本页原始结果。
- [候选顺序循环平衡扩展](../collu_order_balanced_20261230/REPORT_20261230.md)：在同一 120 题上补齐候选顺序循环移位，每模型新增 474 次 DeepSeek 调用，使每个候选在每个呈现位置等暴露。官方标签 B1/coverage/precision 为 55.52%/57.67%/93.35%（Pro）、57.67%/59.47%/93.95%（Flash）；接口归一化 L3 标签下平衡 coverage 仍为 84.05%/85.97%。顺序影响单个选择，但大体上没有改变汇总方向；未做任务/模型顺序交叉、人审或外部模型。
- [契约修复开发试点](../collu_contract_pilot_20261230/REPORT_20261230.md)：在 35 个可修复零通过题上用显式契约让 DeepSeek 两模型新生成候选，候选构造不看测试；32 题候选池无零通过，选择 B1 98.89%/99.63%、precision 均 100%，但候选池近乎全对、选择区分度不足。该试点为开发性/非确认性，未做人审或外部模型。
- [项目委托方确认后的严格契约与标签](../collu_author_confirmed_20261230/REPORT_20261230.md)：用户作为项目委托方签字确认 35 题、排除 `mbpp/743`（不是 MBPP 原作者确认，也不是独立盲审）。旧 35 题 88 个候选在严格原生类型规则下 18 个标签改变、hidden 通过 54→40，新增 3 个零通过题（`mbpp/737`、`mbpp/787`、`mbpp/794`）；契约试点 90 个新候选标签不变。另给 119 题事后严格视图；原 120 题 official 结果不改。

## 文件

- [实验规范](experiment_spec.md)
- [完整报告](REPORT.md)
- [事后审计（零通过/覆盖率/多通过/MBPP 归因）](AUDIT_20261230.md)
- [逐题零通过审计 CSV](results/zero_pass_audit.csv)
- [逐题多通过审计 CSV](results/multi_pass_gate_audit.csv)
- [审计汇总 JSON](results/zero_pass_audit_summary.json)
- [预注册 manifest](preregistration_manifest.json)
- [数据](data/collu_fresh_holdout_120.json)
- [分析结果](results/summary_metrics.json)
- [逐题预测](results/predictions.csv)
- [测试标签](results/test_results.json)
- [选择器记录（V4-Pro）](results/deepseek-v4-pro/records_all.json)
- [选择器记录（Flash）](results/deepseek-flash/records_all.json)

**限制：** 不是新 benchmark，不是新候选来源（GPT-4o-mini / Llama3-8B 与旧 75 题相同），MBPP 占 100/120，HumanEval 仅 20 题；没有人工盲审；没有能力门槛；不写"哪个模型显著更强"。
