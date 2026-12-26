# DATA_ACCESS · 数据、模型与哈希（2026-12-26 外部验证）

这个目录**不重新分发**第三方原文、原始嵌入或模型缓存。它公开：汇总结果、预注册与 SHA-256、脚本，以及从官方源重建输入所需的全部标识。下面是把输入重建到与运行一致的最小说明。

## 1. 仓库里有什么 / 没有什么

| 内容 | 状态 | 原因 |
|---|---|---|
| 报告、预注册、汇总 JSON/CSV、冻结脚本 | 已公开 | 可在无原文情况下审阅 |
| TNEWS 原文、抽样 CSV、由其生成的嵌入 | **不公开** | TNEWS 是 CLUE 公开基准，但 TFDS 将 license 标为 “no known license”，包内 README 无许可证；**public ≠ redistribution permission** |
| AG News 原文、原 MiniLM 嵌入/锚点嵌入 | **不公开** | 沿用原仓库一直以来的 excluded 规则与分发许可注意；可运行原 `v3_real_validation.py` 从官方 HF 数据重建 |
| 5 个嵌入模型缓存（约3.4GB） | **不公开** | 权重已托管在 Hugging Face，MIT/Apache；无需复制进 Git；本文件记录 commit 与权重 SHA |
| 个人数据/学生/通讯等 | 无 | 这里只有公开新闻与聚合指标 |

需要许可的第三方输入请走官方源并遵守其条款；以下说明不构成法律意见。

## 2. 推荐的最小复建：TNEWS 2,000 条样本

在 `v3_chinese_validation_20261226/` 目录运行（只需 Python 标准库）：

```powershell
python recreate_tnews_sample.py --download
```

它会下载 CLUE 官方包、按冻结规则去重抽样、写出 `data/tnews_zh_2000.csv` 并校验 SHA-256。也可以：

```powershell
python recreate_tnews_sample.py --zip C:/path/to/tnews_public.zip --out C:/path/to/tnews_zh_2000.csv
```

**冻结规则（与运行一致）：**

1. 只读公开包 `train.json` 的 53,360 行；每个 `sentence` 先做 `re.sub(r"\s+", " ", s).strip()`。
2. 按规范化后的句子计数；**删除在全部15类中出现次数 >1 的所有句子**。原始共有 **2,097 组**重复句（其中 548 组跨标签冲突）。剩余句子的四类候选为 World 4,060、Sports 3,629、Business 4,778、Sci/Tech 5,185 —— 都超过 500。
3. 四类按 `World → Sports → Business → Sci/Tech` 顺序，用同一个 `random.Random(20261226)` 每类 `sample(candidates, 500)`。候选按原始行序排列；最终结果按原始行号排序，写出 2,000行。
4. CSV 列：`id,sentence,topic_id,topic,source_row`（UTF-8 BOM，`csv.writer` 默认的 `\r\n`）。

**核对：**

- 官方 zip：<https://storage.googleapis.com/cluebenchmark/tasks/tnews_public.zip>
  - bytes (2026-12-26 downloaded): 5,123,575
  - SHA-256 `77c476e70cfe0b014a81b84c6e1db2142a8a2f52f4ae0a8216aa75e673933462`
- 重建的 `tnews_zh_2000.csv` SHA-256：`80972a99c0a767179bce10a94313089edfd47804e87ae3c7dbff2d614a5906d2`（本文件写作时用上述 helper 重跑，**MATCH**）
- 每类500；规范化重复句0。`v3_chinese_validation_20261226/data_manifest_20261226.json` 与 `results/zh_summary_20261226.json` 记录 meta 与模型/嵌入哈希；`data_manifest_20261226.json` 中 `duplicate_groups=2097` 是 2026-12-26 修正后的正确值（之前误写的 27 是“不同频次数”）。

## 3. AG News 2000 的重建路径

原仓库的 `v3_real_validation.py` 会通过 Hugging Face `datasets` 取 `ag_news`：`train[:2000]` 文本 + `test[:100]` anchors；并用 `sentence-transformers/all-MiniLM-L6-v2` 编码。按原仓库的 `requirements-real.txt` 安装后，在 clone 根目录运行（会写 `data/real/` 并可能覆盖已有结果，建议在副本里做）：

```powershell
python v3_real_validation.py
```

2026-12-26 使用的文件与 SHA-256（以此判断是否重建成功）：

| 文件 | SHA-256 |
|---|---|
| `agnews_2000.csv` | `4ea0abef40c7e7907a2d48ac7af218364d63c7b72baef72893be361db19f893c` |
| `embeddings_384.npy`（AG+MiniLM, 2000×384） | `b2dc50c72a269b8f8348fc18c0d7c5a7cf1283483594c088711a0310a5eb094f` |
| `agnews_anchors_100.csv` | `abe50bc800e8ebc4d894abd7d96874176b5c97cabacd84573be8447697c283ee` |
| `anchor_embeddings_384.npy` | `0a7c6c169e9e9b4e6b91fa3d9900a749a5afa978359d193b430a70336d39911d` |

这些 raw/embedding 文件按原仓库策略 **不在 Git 中**。若官方数据集或模型未来更新导致哈希变化，先检查上游版本，不要硬把新数据当旧结果。

## 4. 模型版本与编码约定

统一用 `sentence-transformers` 3.3.1、`transformers` 4.46.3、`torch` 2.5.1+cpu，`SentenceTransformer(..., device="cpu")`，默认模块/pooling，`encode(..., batch_size=64, normalize_embeddings=True, convert_to_numpy=True)`。不使用 query/passage 前缀，**E5-small 除外（两侧都加 `query: `，其官方对非检索/对称任务的用法）**。

| 模型 | 维度 | 许可证 | HF commit | 权重大文件 SHA-256 |
|---|---:|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | 384 | Apache-2.0 | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db` |
| `BAAI/bge-small-zh-v1.5` | 512 | MIT | `7999e1d3359715c523056ef9478215996d62a620` | `354763b9b1357bc9c44f62c6be2276321081ed2567773608c0d0785b61d5a026` |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | 384 | Apache-2.0 | `e8f8c211226b894fcb81acc59f3b34ba3efd5f42` | `eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b` |
| `intfloat/multilingual-e5-small` | 384 | MIT | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | `1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477` |
| `BAAI/bge-m3` | 1024 | MIT | `5617a9f61b028005a4858fdac845db406aefb181` | `b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38` |

- 前3个用 `model.safetensors`；BGE-M3 是 `pytorch_model.bin`（2,271,145,830 bytes）。
- BGE-M3 的 snapshot 若缺 `1_Pooling/config.json`（约190字节），按同一 commit 从 HF 再取该文件——不是模型失败。
- 所有模型均可在 Hugging Face 的模型页/`snapshot_download(repo_id=..., revision=commit)` 获取；本仓库不重发权重。

### 10 个嵌入文件 SHA-256

路径约定：AG 的输入是 `isomorphism_collapse/data/real/{agnews_2000.csv,embeddings_384.npy}`；TNEWS 是 `v3_chinese_validation_20261226/data/tnews_zh_2000.csv`。表里的哈希是运行时的 `.npy`（float32）文件字节哈希；同环境、同版本、同机器应可复现，换硬件/线程少数低位可能不同（先比指标是否一致）。

| 数据 | 模型 | 文件名（原工作区） | SHA-256 |
|---|---|---|---|
| AG | MiniLM | `data/real/embeddings_384.npy` | `b2dc50c72a269b8f8348fc18c0d7c5a7cf1283483594c088711a0310a5eb094f` |
| AG | BGE-small-zh | `v3_2x2_control_20261226/data/agnews_2000_bge_small_zh.npy` | `c09f565a5a478d82530865a4671a04f4dcee479563adc8cb7c34340bc0a867c0` |
| AG | paraphrase-multilingual | `v3_multilingual_control_20261226/data/ag_2000_paraphrase_multilingual.npy` | `d562737c95c1066d1973e35e811c696df08720d11b01df535a15ee2cda1b9ef8` |
| AG | E5-small | `v3_multilingual_candidates_20261226/data/ag_2000_e5small.npy` | `e54bd3f203fd2a7473a9b58e7e1f28b70a3d0be78ffa90305909203a46e398ca` |
| AG | BGE-M3 | `v3_multilingual_candidates_20261226/data/ag_2000_bgem3.npy` | `c132a0d9daf2ca28e274a9074ce36a9f826406fdca7830fa8bc199d39af92e63` |
| TNEWS | BGE-small-zh | `v3_chinese_validation_20261226/data/tnews_zh_2000_bge_small_zh.npy` | `c12120ce0b21ddf86ceda951cd2b59d2ef844b370ba992a150b10e5adf166b1e` |
| TNEWS | MiniLM | `v3_2x2_control_20261226/data/tnews_zh_2000_minilm.npy` | `565c9fbd08a96cfe04936b1f4f4006034a8e0a8ca4450f812c14214749aee8e5` |
| TNEWS | paraphrase-multilingual | `v3_multilingual_control_20261226/data/tnews_2000_paraphrase_multilingual.npy` | `c776b1ffa54c0cd7cd3ce2576895100d576402c0389be54e229d4ed95f411e75` |
| TNEWS | E5-small | `v3_multilingual_candidates_20261226/data/tnews_2000_e5small.npy` | `5e438de504972f45dcfacb6d7af61e17b2f44ab7f0a5a367ad112dc0bff16604` |
| TNEWS | BGE-M3 | `v3_multilingual_candidates_20261226/data/tnews_2000_bgem3.npy` | `8043e74d5d1415b7eed45a5d9440a7cd45da5886c7ee2099c0f350327a7d8aa5` |

各子目录的 `data_manifest*.json`、`results/*summary*.json` 是这些值的权威记录（若与本文不同，以它们和 SHA 文件为准）。

## 5. 完整复跑顺序（原校验环境）

原分析是在仓库外的一个 sibling workspace 运行的，脚本假设：

```
workspace/
  isomorphism_collapse/                     # 本仓库
  v3_chinese_validation_20261226/           # 从本包复制出去
  v3_audit_improvement_20261226/
  v3_2x2_control_20261226/
  v3_multilingual_control_20261226/
  v3_multilingual_candidates_20261226/
  .v3deps/                                  # numpy/sklearn/torch/transformers/sentence-transformers
```

从本包把五个 `v3_*` 子目录复制到 clone 旁边（不是 clone 里），安装一个含上述依赖的 Python 环境；若不用 `.v3deps`，按脚本的 import 自行安装。执行顺序与我们一致：

1. **AG 数据/embedding**：在 clone 里按 `requirements-real.txt` 运行 `v3_real_validation.py`（顺便生成 `data/real/*`）。
2. **TNEWS**：在 `v3_chinese_validation_20261226/` 运行 `python recreate_tnews_sample.py --download`。
3. `v3_audit_improvement_20261226/`: `python run_analysis.py` → `python run_followup.py`（先验新 seeds 预注册）。
4. `v3_chinese_validation_20261226/`: `python run_chinese_validation.py`。
5. `v3_2x2_control_20261226/`: `python run_2x2_controls.py`。
6. `v3_multilingual_control_20261226/`: `python run_multilingual_control.py`。
7. `v3_multilingual_candidates_20261226/`: `python run_multilingual_candidates.py e5small` → `... bgem3` → `python summarize_common_seeds.py`。

预注册/脚本的哈希在每子目录，脚本运行时会先验证对应的预注册 SHA。**没有一键复现环境**；这是为了审计而保存的冻结副本。模型未缓存时首次下载耗时长（尤其 BGE-M3 2.27GB）；无 GPU 也可跑，但时间不同。

## 6. 验 hash / 如何判断自己复现成功

PowerShell：

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath <file>
```

Python：

```python
from pathlib import Path; import hashlib
print(hashlib.sha256(Path("file").read_bytes()).hexdigest())
```

先查 `tnews_zh_2000.csv` 的 `80972…`，再查 AG News 与各嵌入/模型权重表。**哈希不匹配时**：先检查 zip 版本、去重与抽样逻辑（是否删了所有重复句）、`utf-8-sig`/换行（CSV）、模型 commit、模型前缀（E5 两侧加 `query: `）、依赖版本与设备；不要直接比较指标。浮点哈希可因硬件/线程不同而变，此时先比报告的均值与区间是否一致，并注明差异。

## 7. 勘误

- `v3_chinese_validation_20261226/data_manifest_20261226.json` 与 `results/zh_summary_20261226.json` 里的 `duplicate_groups` 原写 27（其实只是不同的重复频次数）；2026-12-26 修正为 **2097**。`run_chinese_validation.py` 的统计式已修。样本、样本 SHA 和任何结果数字均未变。
- TNEWS 许可标注见 <https://www.tensorflow.org/datasets/community_catalog/huggingface/clue>（“no known license”）；本仓库没有取得额外授权。若这成为发表障碍，应联系数据发布方或改用明确 CC 许可语料。
- 这些数据是新闻主题代理，不是“同 Schema/任务等价”的人类标签；不构成公平性、真实 LLM 幻觉或因果结论。
