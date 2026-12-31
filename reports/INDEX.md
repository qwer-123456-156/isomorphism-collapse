# 实验目录索引

本表只收录根目录下带 README 的实验/报告目录；工具包、交接包、设计稿、确认记录、旧发布快照、评审整改记录与基础数据/文档目录不在四档表内。

| 档位 | 目录 | 一句话说明 | 该读哪一个文件 |
|---|---|---|---|
| 主结果（可引用，未人工确认） | [gate_leak_frontier_review_20261230](../gate_leak_frontier_review_20261230/README.md) | 强模型二轮复核：预注册分析已完成；没有独立人工评审；目录自述为强模型敏感性/复核分析，不构成经独立人工确认的外部基准。 | [REPORT.md](../gate_leak_frontier_review_20261230/REPORT.md) |
| 事后敏感性（非确认性） | [classeval_zero_pass_audit_20261231](../classeval_zero_pass_audit_20261231/README.md) | ClassEval 零通过任务作者侧事后审计；离线、零 API、无独立人工评审。 | [REPORT_20261231.md](../classeval_zero_pass_audit_20261231/REPORT_20261231.md) |
| 事后敏感性（非确认性） | [code_line_desk_20261231](../code_line_desk_20261231/README.md) | T6 Code-Line Desk Analysis (D1/D2)；post hoc desk analysis；零新增 API、非确认性。 | [D1.md](../code_line_desk_20261231/D1.md) · [D2.md](../code_line_desk_20261231/D2.md) |
| 事后敏感性（非确认性） | [collu_author_confirmed_20261230](../collu_author_confirmed_20261230/README.md) | 确认后的严格契约与标签重算：事后应用确认；非独立人工审核、非确认性验证。 | [REPORT_20261230.md](../collu_author_confirmed_20261230/REPORT_20261230.md) |
| 事后敏感性（非确认性） | [collu_interface_normalization_20261230](../collu_interface_normalization_20261230/README.md) | 测试接口/表示归一化敏感性（事后）：POST_HOC_SENSITIVITY；不是新 benchmark、不是独立确认、不是人工审查。 | [REPORT_20261230.md](../collu_interface_normalization_20261230/REPORT_20261230.md) |
| 事后敏感性（非确认性） | [collu_order_balanced_20261230](../collu_order_balanced_20261230/README.md) | 候选呈现顺序循环平衡扩展：预注册 3cc0c3d3；检验原结果和接口归一化覆盖提升是否依赖特定顺序。 | [REPORT_20261230.md](../collu_order_balanced_20261230/REPORT_20261230.md) |
| 纯合成（非实测） | [synthetic_safety_governance_20261226](../synthetic_safety_governance_20261226/README.md) | 合成安全治理原型：纯合成；不是实测治理效果；not_for_production。 | [README.md](../synthetic_safety_governance_20261226/README.md) |
| 纯合成（非实测） | [semcache_holdout_20261231](../semcache_holdout_20261231/README.md) | 语义缓存留出实验：合成确定性题集上的受控实验；零 LLM API，嵌入使用本地 BGE 快照；不是真实用户研究、不是生产部署、不是外部或人工复核；T5 真人研究未启动。 | [REPORT_SEMCACHE.md](../semcache_holdout_20261231/REPORT_SEMCACHE.md) R3 增补：G1 在两个嵌入四个阈值下误杀 0/800、拦截 987/987；仅限可形式化参数的合成设定。见 [增补](semcache_R3_addendum_20261231.md)。 |
| 探索性（小样本） | [gate_leak_blind_review_20261230](../gate_leak_blind_review_20261230/README.md) | Collu-Bench 门漏网盲审与多 LLM 敏感性分析：没有真实人类评审；结果仅说明本小样本上的敏感性。 | [REPORT.md](../gate_leak_blind_review_20261230/REPORT.md) |
| 探索性（小样本） | [benchmark_pilot_20261229](../benchmark_pilot_20261229/README.md) | TruthfulQA 最小对照（负结果）：小样本、小模型、负结果的探索；未写入 Atlas。 | [RESULT_CARD.md](../benchmark_pilot_20261229/RESULT_CARD.md) |
| 探索性（小样本） | [benchmark_pilot_collu_20261229](../benchmark_pilot_collu_20261229/README.md) | Collu-Bench 衍生代码候选接受试点（mixed）：探索性小样本；选择模型未通过能力检查；未进核心/Atlas。 | [RESULT_CARD.md](../benchmark_pilot_collu_20261229/RESULT_CARD.md) |
| 探索性（小样本） | [benchmark_pilot_collu_7b_20261229](../benchmark_pilot_collu_7b_20261229/README.md) | 7B 选择器复测（仍 mixed）：探索性小样本；选择模型仍未通过能力检查；未进核心/Atlas。 | [RESULT_CARD.md](../benchmark_pilot_collu_7b_20261229/RESULT_CARD.md) |
| 探索性（小样本） | [benchmark_pilot_collu_api_20261229](../benchmark_pilot_collu_api_20261229/README.md) | 托管 DeepSeek 强选择器复测（预注册主终点为正，仍有边界）：探索性小样本；未进核心/Atlas。 | [RESULT_CARD.md](../benchmark_pilot_collu_api_20261229/RESULT_CARD.md) |
| 探索性（小样本） | [benchmark_pilot_collu_api_20261229_stage2](../benchmark_pilot_collu_api_20261229_stage2/README.md) | Collu-Bench 托管 API pilot · 阶段二：探索性小样本 pilot；无真人复核；未进核心。 | [RESULT_CARD.md](../benchmark_pilot_collu_api_20261229_stage2/RESULT_CARD.md) |
| 探索性（小样本） | [classeval_fresh_holdout_20261230](../classeval_fresh_holdout_20261230/README.md) | ClassEval 新留出实验：探索性类级代码选择留出实验；不是官方成绩、不是新 benchmark、不是人工盲审、不是确认性验证。 | [REPORT_20261231.md](../classeval_fresh_holdout_20261230/REPORT_20261231.md) |
| 探索性（小样本） | [collu_fresh_holdout_20261230](../collu_fresh_holdout_20261230/README.md) | 全新留出验证 · Collu-Bench shard 4 未用任务（120 题）：探索性小样本留出验证；不是新 benchmark、不是全量、不是官方成绩、不是真实世界正确率。 | [REPORT.md](../collu_fresh_holdout_20261230/REPORT.md) |
| 探索性（小样本） | [collu_contract_pilot_20261230](../collu_contract_pilot_20261230/README.md) | 契约修复开发试点：开发性试点；非确认性；不是人工审核、不是新 benchmark。 | [REPORT_20261230.md](../collu_contract_pilot_20261230/REPORT_20261230.md) |
| 探索性（小样本） | [v3_external_validations_20261226](../v3_external_validations_20261226/README.md) | V3 外部验证与审计可见性记录：探索性复核；不是生产系统，也不是“降幻觉”的证明。 | [README.md](../v3_external_validations_20261226/README.md) |

本索引只做归类，不改变任何原始报告的口径与结论。

口径说明：本仓库中“委托方”“项目委托方”等词均指项目作者本人，不指任何外部机构；相关签字均为作者自签，非独立、非盲审，不构成外部验证。
