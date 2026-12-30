# VerifyKit v0.1

**可复核的多评审者验证试点包。**  
面向“题面是否明确、候选是否违反明确要求、hidden 测试是否与题面一致”这类高风险判断，提供一套**预注册、盲化、固定输出 schema、跨顺序一致性和可复算审计**的最小工具链。

- 版本：`0.1.1`
- 许可证：随仓库。代码 AGPL-3.0-or-later；文档 CC BY 4.0。
- 依赖：Python 3.10+，**仅标准库**。
- 当前状态：研究原型；**没有外部试点、没有独立人工评审数据**。不是现成的判分器或真值系统。
- 第一次用：先看 [TUTORIAL.md](TUTORIAL.md)。

## 1. 它解决什么

把一次“谁来判断候选代码是否符合题面”的评审，做成可以检查和复算的流程：

1. 从 items 文件生成**盲化任务文件**（题面 + 候选代码，随机 job token，两种内容顺序）；
2. 按固定 JSON schema 收集评审者回答；
3. 校验回答：字段、类型、verdict、violate 所需反例、非 violate 时空字段；
4. 按“同一评审者两个顺序都有效且同判”计算 item verdict；
5. 给出候选级 A/B/C、任务级保守汇总、评审者两两一致率、模型内顺序一致率；
6. 输出 SHA-256 清单和可长期保存的 CSV / JSON。

**A/B/C 定义：** A = 所有评审者的 item verdict 均为 `violates`；C = 均为 `satisfies`；其余为 B（包括 `uncertain`、`split`、缺失/无效）。**B 不等于“没有违规”**，只表示未达到全评审者的一致阈值。

## 2. 它明确不做什么

- 不调用任何 LLM / API，不把模型判定当基准；
- **不执行候选代码**，不自动运行 visible/hidden 测试；
- 不替代独立人工评审，不自动修改 benchmark、题面或测试；
- 不解决 agent 评审的系统上下文暴露问题：如果评审者是 DSH/其他 agent，需要额外记录其记忆、工具和版本，并把它当作限制；
- 不提供统计功效或全国性结论；小样本试点的结果仅对本批样本和流程负责。

## 3. 快速开始

```powershell
cd verification_kit

# 1) 跑内置单元测试（覆盖 build / validate / analyze / missing-input）
python -m unittest discover -s tests -v

# 2) 合成机制演示：模拟 build -> 填回答 -> validate -> analyze
python examples\run_smoke.py

# 3) 用真实 19 条复核记录验证通用分析器能重现发布结果
python examples\check_published_frontier.py
```

`examples/run_smoke.py` 只演示机制，不叫新证据；`check_published_frontier.py` 只读旧复核数据，在临时目录复算，不改旧结果。

## 4. 真实试点的命令流程

```powershell
# ① 构建盲化任务
python -m verifykit build `
  --items path\to\items.jsonl `
  --out path\to\pilot_run `
  --reviewers reviewer-a reviewer-b reviewer-c `
  --seed 20261230

# ② 把 jobs 分发给评审者；每个回答写到
#    responses/<reviewer>/<job_token>.json。
#    回答格式见 schema/response.schema.json。

# ③ 校验、汇总、生成可复算清单
python -m verifykit validate --run path\to\pilot_run
python -m verifykit analyze  --run path\to\pilot_run
python -m verifykit manifest --run path\to\pilot_run
```

查看 `pilot_run/call_manifest.json` 可得到每个评审者 × 每个 job 的预期输出路径。**映射文件不要发给盲审者**：`items_meta.json` 和 `review_jobs.json` 只在协调者侧。

### items 输入格式

JSONL，一行一个候选：

```json
{"item_id":"example-1","task_id":"task-1","problem_statement":"Write add(a,b) returning a+b.","candidate_code":"def add(a,b):\n    return a+b\n"}
```

必填：`item_id`、`task_id`、`problem_statement`、`candidate_code`。可选的 `meta` 对象只保存在协调者侧的 `items_meta.json`，不会写进盲化任务文件。**不要在 candidates 文本里写旧标签、旧 verdict 或来源模型名。**

### 严格回答 schema

回答必须是一个 JSON object，恰好四个 string 字段：

- `verdict`：`satisfies` / `violates` / `uncertain`；
- `failed_requirement`：`violates` 时非空，其余为空；
- `counterexample`：`violates` 时非空，其余为空；
- `reason`：必须非空。

不接受 markdown fence、额外字段或把违反项放在自由文本中。详见 [schema/response.schema.json](schema/response.schema.json)。

## 5. 输出

在 run 目录：

- `validation.json` — 每个 call 是否有效、错误原因、每个评审者缺失数；
- `review_analysis.json` — 逐 item 的评审者 item verdict、pooled 计数、候选/任务分类、两两一致率、顺序一致率；
- `review_items.csv`、`review_tasks.csv` — 可直接打开的汇总表；
- `pairwise_agreement.json` — 两两 exact agreement（按顺序明细）；
- `a_counterexamples.json` — A 类的原始 `failed_requirement` / `counterexample` / `reason`，供人工核查；
- `result_manifest.json` — 整个 run 目录的 SHA-256 清单（由 `manifest` 命令生成）。

## 6. 与已有 19 条 gate-leak 复核的关系

`examples/check_published_frontier.py` 是只读兼容性验证：把已公开的 19 条候选和 114 个回答放进通用 VerifyKit 布局，分析器得到：

- 候选级 **A=15、B=4、C=0**；
- 任务级 **A=14、B=3、C=0**；
- 与已发布 [gate_leak_frontier_review_20261230](../gate_leak_frontier_review_20261230/SUMMARY_AND_BOUNDARIES.md) 的逐项类别一致。

这只是“同一规则可被通用工具复现”的兼容性检查，不是新的独立验证。原报告中的限制仍然适用：没有独立人工评审；评审是 payload-blind / context-exposed 的 agent-mediated review。

## 7. 真实人工试点

工具解决“怎么组织与复算”；**独立性、盲法、样本框、人类裁定和伦理**需要执行机构自己承担。请使用：

- [PILOT_PROTOCOL.md](PILOT_PROTOCOL.md) — v0.1 试点协议草案（角色、样本、分析、停止规则、隐私与伦理）；
- [templates/human_review_form.csv](templates/human_review_form.csv) — 人工评审表单；
- [templates/reviewer_instructions.md](templates/reviewer_instructions.md) — 固定判定说明；
- [templates/response.example.json](templates/response.example.json) — JSON 回答示例。

VerifyKit 不自动招募评审者，也不把 LLM/agent 回答当作独立人工审核。若要把真实人工试点接入分析，建议先在 20–50 个候选（含正确/无违规对照）上做小规模试运行，固定表单和指标后再扩大。

如需讨论试点，请使用 [Pilot request issue](https://github.com/qwer-123456-156/isomorphism-collapse/issues/new?template=pilot_request.yml)。

## 8. 适用边界

- 适用于 Python/代码类候选的“题面 ↔ 候选”一致性审查；语言/领域改变时需同时修改说明并记录协议变更。
- 固定要求至少两个具名评审者、两种顺序（v0.1 不提供单人快速通道）；这是流程约束，不代表任意两个评审者都独立。
- 结果只对本批 items、评审者、说明与路由成立；不能推断总体准确率、公平性或国家科研绩效。
- 合成样例是机制测试，不是证据；正式结论需要协议、原始回答、独立人工裁定与外部复算。

## 9. English summary

**VerifyKit v0.1** is a dependency-free pilot toolkit for preregistered, blinded verification reviews of code candidates against problem statements. It builds blinded jobs, validates strict JSON answers, computes cross-order reviewer consensus (A/B/C), pairwise agreement, task-level conservative summaries, and SHA-256 manifests. It does not call models, execute untrusted code, or replace independent human judgment. See [PILOT_PROTOCOL.md](PILOT_PROTOCOL.md) for the human pilot protocol and [examples/check_published_frontier.py](examples/check_published_frontier.py) for a read-only compatibility check against the published 19-item review.
