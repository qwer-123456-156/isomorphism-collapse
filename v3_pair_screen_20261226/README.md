# V3 最小文本对筛查器（demo）· 2026-12-26

这是一个**能输入自己的数据、得到筛查输出**的最小命令行演示。它封装的是 V3 的“嵌入余弦 + 阈值”部分：

> 你的校准集定义**什么算同/不同** → 用同一模型算向量 → 在校准集拟合阈值 → 对你的文本对输出 `accept` / `review` / `reject`。

**它不是**事实核验、不是“模型置信度”、不是真伪判断，也**不是 V4**：V1 的独立挑战/约束检查、真实 LLM 长链、人工复核与申诉都**没有接进这个 demo**。不要把它当成已经验证过的通用幻觉解决方案。

> **想要点按式网页版？** 见 [`relation_app/README.md`](relation_app/README.md)：一个离线单页“小程序”，把同一件事的两种表达拆成 **同角度·近义改写 / 同题·异角 / 同角度·结论冲突 / 不同问题 / 还判不了**。它**不调用模型来替你判定**，而是把你对三问的判断结构化、留痕、可导出。

## 1. 准备两份 CSV（UTF-8，可带 BOM）

**校准集：`calibration.csv`** —— 必须有一小批**带标签**数据（列名固定）：

```csv
id,text_a,text_b,label
c001,文本一,文本二,1
c002,文本三,文本四,0
```

- `label=1` 表示这两个文本属于你关心的“同一类”（同一 Schema/同义/同一任务——**由你定义并保持稳定**）；
- `label=0` 表示不是；
- 两类都必须有；每类至少2条才能拟合/评估，**实际应远多于2条**；标签必须由你/领域专家确定，不是模型说的。
- 去掉重复的 id/自配对；校准集应代表你要筛查的数据分布，**不要和 input 重复**。

**待筛集：`input.csv`** —— 不需要 label：

```csv
id,text_a,text_b
q001,待判断的文本一,待判断的文本二
```

空白、重复 id、缺列都会报错。示例见 `examples/calibration.example.csv` 与 `examples/input.example.csv`（**只是格式模板，不能拿来当正式校准**）。

## 2. 安装 & 运行

Python 3.10+，依赖：`pip install -r requirements.txt`（numpy、sentence-transformers；首次会下载模型）。

> **如果连 huggingface.co 超时**：可先设镜像 `$env:HF_ENDPOINT = 'https://hf-mirror.com'`；若模型已缓存，可加 `$env:HF_HUB_OFFLINE='1'`；也可把 `--model` 指向你本地的模型快照目录。本项目的运行环境用的就是镜像。

从本目录运行（PowerShell；其它 shell 同样）：

```powershell
python screen.py `
  --calibration .\calibration.csv `
  --input .\input.csv `
  --outdir .\out `
  --target-precision 0.80 `
  --min-hits 50
```

显式选择模型/缓存/前缀（例如你已有缓存，或用英文模型/E5）：

```powershell
python screen.py --calibration calibration.csv --input input.csv --outdir out `
  --model BAAI/bge-small-zh-v1.5 --target-precision 0.80 --min-hits 50 --review-band 0.01
```

- 默认模型：`BAAI/bge-small-zh-v1.5`（中文）。英文可换 `sentence-transformers/all-MiniLM-L6-v2`；多语言可试 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`。
- **E5 系列**要用官方 `query: ` 前缀（两侧都加）：加 `--prefix "query: "`。其它模型一般不加前缀。
- `--hf-cache PATH` 可指定模型缓存；`--seed` 控制校准集分层拆分（默认0）；`--eval-fraction` 默认0.30；`--batch-size` 默认64。
- 阈值原来按 `np.linspace(0.05,0.90,171)` 的做法在别的数据上会撞到上界；这个 demo 在**拟合段的实际相似度值**里选阈值，避免人为上界（但仍只是 demo）。

## 3. 它做了什么（可复算）

1. 读取两份 CSV；每个不同的文本只编码一次。
2. 用同一个嵌入模型把文本变成归一化向量，算 `text_a` 与 `text_b` 的余弦相似度。
3. 把校准集按标签分层拆为 **拟合段 / 评估段**（默认70%/30%，`--seed` 固定）。**阈值只在拟合段选**：
   - 候选阈值 = 拟合段出现过的相似度值；
   - 取满足 **拟合 precision ≥ `--target-precision` 且 TP ≥ `--min-hits`** 的最低阈值（若多个，这给该约束下最大的 recall）。
   - 若没有阈值满足：**报错退出，不 fallback、不编造一个阈值**；提示降目标、减 `min-hits`、加标签或换模型。
4. 用评估段（未参与选阈值）报告 precision / recall / 覆盖；同时在 `summary.json` 保存拟合段指标。
5. 对输入：
   - `accept`：相似度 ≥ 阈值；
   - `review`：`阈值 − review_band ≤ 相似度 < 阈值`（默认 band=0.01）——**只是要人工看一眼的边界带，不是通过**；
   - `reject`：更低。

> `review` 不是经过验证的第三类概率；`accept` 也不是“正确”。阈值只在你的校准集分布下有效。

## 4. 输出（`--outdir`）

- **`decisions.csv`**：`id,similarity,decision,threshold,review_band,model`（不回写原文本；用 id 与原输入 join）。
- **`summary.json`**：模型/前缀/维度、阈值、拟合与评估指标、校准/输入份数、accept/review/reject 计数、输入文件 SHA-256。
- **`summary.md`**：一页中文摘要 + 必读限制。
- 终端会打印阈值、评估段 precision/recall 和三类数量。

示例评估字段：`precision` = TP/(TP+FP)，`recall` = TP/(TP+FN)，`coverage` = 被 accept 的输入比例（仅在校准评估段；不是输入的实际命中率）。输入没标签，所以**本工具不会、也不能计算输入集的准确率**。

**作者本地 smoke（不是验证）**：用已有的 TNEWS 本地样本取 600 个文档的 179,700 对作校准、另 200 个文档的 19,900 对作 input（同源）；BGE-small-zh、`target_precision=.80, min_hits=50` 得到阈值 0.5377；校准评估段 precision 82.45%、recall 1.16%；input 输出 accept 60 / review 23 / reject 19,817。只说明“流程能跑通”，**不是外部效度或真实任务效果**；原文不随仓库分发。

## 5. 什么时候这结果不可靠

- 校准标签很少、偏类、与 input 分布不同（不同主题/长度/来源/语言）→ 阈值和指标不适用。
- 换嵌入模型/加前缀/改 pooling → **必须重新校准**；阈值在不同模型/数据间不转移（见 DATA_ACCESS / 本项目 2026-12-26 报告）。
- 在 `calibration` 上评估会过于乐观；这里虽用了拆分，但只有一份很小的数据，评估段方差仍大。
- 这是“相似度筛查”：不是事实核验、不是因果、没有实际人类复核，不应用于招聘/升学/贷款/医疗等高风险决定。
- 输出不含原文；若 id 或模式本身敏感，请自己保护输出文件。

## 6. 你如果只有 unlabeled 数据怎么办

**不能定阈值，也不能评价。** 没有标签时最多只能得到相似度排名；不应该把它叫“判断”。先请领域里的人做小批双标校准集，看标注一致率，再运行。

## 7. 文件

- `screen.py` — CLI
- `requirements.txt`
- `examples/calibration.example.csv`、`examples/input.example.csv` — 模板（非真实训练集）
- 更上游的数据/模型哈希与重建：`../v3_external_validations_20261226/DATA_ACCESS.md`

版本：`0.1-demo`（2026-12-26）；仅是 V3 的筛查层，不是 V4。
