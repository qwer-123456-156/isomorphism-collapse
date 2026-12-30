# VerifyKit 上手教程（5–10 分钟）

这份教程只教你怎么跑通流程。它不会调用模型、不会运行候选代码，也不会告诉你是谁对谁错。

## 1. 打开 PowerShell，进入工具目录

```powershell
cd C:\Users\21182\Documents\deepseek-harness\default-workspace\isomorphism_collapse\verification_kit
python --version
```

Python 需要 3.10 或以上；这个工具没有第三方依赖。

## 2. 先跑内置测试和机制演示

```powershell
python -m unittest discover -s tests -v
python examples\run_smoke.py
```

预期：

- 6 个单元测试全部 `ok`；
- `run_smoke.py` 输出 `A=1 / B=1 / C=1`，调用统计为 `18 planned / 18 valid`。

`run_smoke.py` 会打印一个 `output_dir`。打开那个目录，你会看到：

```text
run/
  jobs/                    # 盲化的任务文件
  responses/               # 评审者写出的 JSON 回答
  review_jobs.json         # job token → item/order 的映射（只给协调者看）
  call_manifest.json       # 每个评审者的预期输出路径
  review_analysis.json     # 主分析结果
  review_items.csv         # 每个候选的点评汇总
  review_tasks.csv         # 任务级保守汇总
  pairwise_agreement.json  # 评审者两两一致率
  validation.json          # 校验结果
```

这是**合成演示**，只用来证明程序能跑通，不是证据。

## 3. 可选：用已发布的 19 条复核做兼容复跑

```powershell
python examples\check_published_frontier.py
```

预期得到 `A=15 / B=4 / C=0`、任务级 `A=14 / B=3 / C=0`。这是只读兼容性检查，不改旧结果，也不是新证据。

## 4. 用你自己的 3 条候选走一遍

### 4.1 准备 items 文件

复制 `examples\smoke\items.jsonl`（或新建一个 `.jsonl`），每行一个候选，至少包含：

```json
{"item_id":"my-001","task_id":"my-task-1","problem_statement":"Write add(a, b) returning a+b.","candidate_code":"def add(a,b):\n    return a-b\n"}
```

- `item_id`：唯一编号；
- `task_id`：同一题目的分组 id；
- `problem_statement`：题面；
- `candidate_code`：候选代码；
- 不要把旧标签、旧 verdict、来源模型名或 hidden 测试写进候选正文；这些不应给盲审者看到。

### 4.2 生成盲化任务

```powershell
python -m verifykit build `
  --items .\my_items.jsonl `
  --out .\my_run `
  --reviewers reviewer-a reviewer-b reviewer-c `
  --seed 20261230
```

要求：

- 输出目录必须是**新的/空的**；
- 至少两个具名评审者；
- 每个候选都会生成 `spec_first` 和 `code_first` 两个任务；
- job 文件里只有 fixed instructions、题面、代码，不含 `item_id` 和 `task_id`。

生成后，把 `my_run\jobs\J01.md`、`J02.md`……分发给评审者。**不要把 `review_jobs.json` 或 `items_meta.json` 发给盲审者**，它们是协调者侧的身份映射。

### 4.3 收集回答

根据 `my_run\call_manifest.json` 中每条 call 的 `output_file`，让对应评审者写入：

```text
my_run\responses\<reviewer>\<job_token>.json
```

严格 JSON，恰好四个 string 字段：

```json
{
  "verdict": "violates",
  "failed_requirement": "The function must return the sum of a and b.",
  "counterexample": "add(2, 3) returns -1, but 2 + 3 = 5.",
  "reason": "The implementation computes a - b."
}
```

规则：

- `verdict` 只能是 `satisfies` / `violates` / `uncertain`；
- `violates` 时 `failed_requirement` 和 `counterexample` 必须非空；
- `satisfies` / `uncertain` 时这两项必须是空字符串；
- `reason` 必须非空；
- 不接受 markdown fence、额外字段、自由文本。

如果是人工评审，先看 `PILOT_PROTOCOL.md` 和 `templates\human_review_form.csv`。当前 v0.1 的 `analyze` 命令读取的是 JSON 回答；人工评审的 CSV 表单用于协议与记录，正式进入 `analyze` 前需要转换成同一个 JSON 布局。

### 4.4 校验、分析和生成清单

```powershell
python -m verifykit validate --run .\my_run
python -m verifykit analyze  --run .\my_run
python -m verifykit manifest --run .\my_run
```

先看 `validate` 的输出：如果 `missing_files` 或 `invalid` 不为 0，先打开 `my_run\validation.json` 看每条错误，不要急着解读 A/B/C。

然后看：

- `my_run\review_items.csv`：逐候选结果；
- `my_run\review_tasks.csv`：按 task 的保守汇总；
- `my_run\review_analysis.json`：完整结构；
- `my_run\pairwise_agreement.json`：评审者两两一致率；
- `my_run\a_counterexamples.json`：A 类的原始反例。

## 5. A / B / C 怎么读

- 同一评审者 × 同一候选：两个顺序都必须合法且 verdict 相同，才算这个评审者的 item verdict；否则是 `split`。
- **A**：所有评审者的 item verdict 都是 `violates`。
- **B**：其余所有情况，包括 `uncertain`、`split`、缺失/无效。
- **C**：所有评审者的 item verdict 都是 `satisfies`。

B 不是“没问题”，只表示没有达到“所有评审者都一致判违规”。A 也不是已经证实的事实，只是强模型/答辩者的输出。需要人工再看反例。

## 6. 常见错误

| 错误 | 原因 / 处理 |
|---|---|
| `output directory is not empty` | 换一个新的 `--out` 目录；工具不会覆盖已有 run |
| `v0.1 requires at least two distinct named reviewers` | 至少给两个不同的评审者名字 |
| `invalid` 很多 | 检查是否漏了回答文件，或 JSON 有 fence、额外字段、空字段不合规 |
| `violates` 被拒 | 必须同时填 `failed_requirement` 和 `counterexample` |
| `satisfies`/`uncertain` 被拒 | 这两项必须留空，不能填“无”或“N/A” |
| 想改 items 后重跑 | 新建 run 目录，不要覆盖旧 run 和旧回答 |

## 7. 用在哪

- LLM/agent 评审者：把 job 发给它，要求只读该 job、写出指定 JSON；记录模型、路由、参数、工具和上下文限制。
- 人工评审者：按 `PILOT_PROTOCOL.md`，至少两名独立评审者；每人只做自己的任务；记录时间、置信度、冲突和分歧。
- 不要把任意候选代码直接在本机运行；本工具不执行代码。hidden 测试或沙箱执行需要另设独立环境。

## 8. 最短路径

```text
编辑 items.jsonl
→ python -m verifykit build
→ 把 jobs/ 分发给评审者
→ 按 call_manifest.json 写好 responses/
→ python -m verifykit validate
→ python -m verifykit analyze
→ python -m verifykit manifest
```
