# P2 展示层同步记录（Atlas / 公共站 / 作品集）

**日期：** 2026-12-29。**性质：** 只同步展示层（公共站页面、Atlas 独立入口、公共站清单/README、作品集新条目）。**冻结实验核心、旧算法/种子/结果 JSON/CSV/旧 API pilot、TruthfulQA、本地 1.5B/7B 负结果均未改。**

## 1. 冻结核心 vs 展示层

- **旧仓库（`isomorphism_collapse/`，不含本 stage2 目录）**：533 个受保护文件，前后 **0 变化**；tree hash 前后均为
  `507ec28401ae78a65304489d7ee2f3d4a2669e761034bd7fb9ab052f7f794e3a`。
- **外层受保护快照（旧 398 文件）**：**395 个原文件 0 变化**；3 个公共站展示文件更新；另新增 3 个展示/作品集文件。外层 after tree hash 因展示层更新而变化（before `8d96d8e2…`，after `c9f0dcf3…`），所有改动逐文件列在下表并通过 [old_core_hash_after.json](old_core_hash_after.json) 的 `comparison.external` 明确标出。
- **未改：** 既有简历 `.pdf` / `.docx`、`portfolio_deepseek_ext/00_ONE_PAGER_JD.md` 与其他旧作品集文件、`atlas_revision_20261227/`、旧实验目录。新增作品集文件不替换旧主证，不合并数字。

### 3 个更新的原展示文件

| 文件 | 改前 SHA-256 | 改后 SHA-256 | 变更 |
|---|---|---|---|
| `public_site_20261219/README.md` | `ba55e89a…` | `89f947ad…` | 记录 2026-12-29 独立实验页与 v17 自查修正 |
| `public_site_20261219/site_manifest.json` | `70db2e50…` | `16521272…` | 版本 `2026-12-29-v17`；29 个非 manifest 文件哈希刷新 |
| `public_site_20261219/atlas_20261226/index.html` | `3bd64b57…` | `b114c65a…` | 五项卡片下方新增独立实验卡/入口；footer 日期；旧词“实际锚点”改为“派生材料锚点” |

完整前后哈希见 `old_core_hash_before.json` 与 `old_core_hash_after.json` 的 `external.files`。

### 3 个新增文件

| 文件 | SHA-256 | 用途 |
|---|---|---|
| `public_site_20261219/experiments/collu_api_stage2/index.html` | `299cc308…` | 独立实验结果页：批准定位短语、两轮结果、二选一、门审计状态、成本/稳定性和证据链接 |
| `portfolio_deepseek_ext/11_INDEPENDENT_PILOT_20261229.md` | `6a595e8d…` | 作品集独立条目；不替换 `00` 主证 |
| `application_materials_deepseek_20261225/20261229_update/portfolio_one_liner.md` | `87df5a14…` | 简历/作品集一句话素材；逐字使用批准短语；既有 PDF/DOCX 未改 |

## 2. 公共站入口与提交

- 独立实验页（线上 200）：<https://qwer-123456-156.github.io/isomorphism-public/experiments/collu_api_stage2/>
- Atlas 独立入口（线上 200；总览五项卡片下方，id `independentExperiment`）：<https://qwer-123456-156.github.io/isomorphism-public/atlas_20261226/#independentExperiment>
- 公共站仓库 `qwer-123456-156/isomorphism-public`（初版与措辞修正）：
  - `6927ffc7c03d07a67fdf08e54960f51933c5f000` — 新增独立页、Atlas 入口、公共站 README/manifest v16；
  - `a75ab0dc46fd346c21cfab3224828582e1cdea18` — Atlas 旧词“实际锚点”改“派生材料锚点”，刷新 manifest 哈希。
  - `9dfdfbca1d7de0e58888fbc9462eaa095717dfc9` — 自查修正：Flash 的 B2-matched CI 下界 +2.64、旧费用合计 0.69856584、区分 I1 错误接受与候选级门漏网；manifest v17。
  - 两次提交记录在工作区 `github_update_20261227/public_collu_api_stage2_20261229.json`。
- 主仓库 `qwer-123456-156/isomorphism-collapse`：本文件、`cost_and_stability.md`、二选一位置效应与 stage2 文档更新提交为 `c1463aabc80ed6a7e3083abf72b934553686223f`。

## 3. 旧说法回归检查

**当前公共站**（`public_site_20261219/` 全部 `.html/.md/.json/.js/.css`）逐词扫描结果：

| 旧说法/旧口径 | 命中 |
|---|---:|
| `五层一条线` | 0 |
| `数字都是合成示例` | 0 |
| `实际内容锚点` | 0 |
| `实际锚点`（同义残留检查） | 0 |
| `内容锚点` | 0 |
| `标题锚点` | 0 |

- Atlas 中唯一残留的“实际锚点”链接标签已改为“派生材料锚点”，并已刷新 manifest。
- 历史资料（`CURRENT_DESIGN_ATLAS_20261226.md`、`atlas_revision_20261227/` 评审记录、旧审校/自审文件）仍可能包含旧称；它们是历史草稿或修订对照，不是当前公共站页面，不为“消词”而篡改历史记录。当前公共站与阶段二结果文档不把旧说法用作现行口径；仅在边界/禁令/历史说明中引用。
- 新分片 `experiment_spec.md` 是哈希锁定的预注册文件，原文保留提交时的“未进核心/Atlas”措辞；后续展示阶段只在 Atlas 总览下方新增独立实验入口，不并入五项主结构，也不改动该预注册文件或其哈希。
- 公开站与主仓库旧结果均未引入旧口径；新增独立实验卡明确“不与五项并列、不混用数字”。

## 4. 页面/仓库验证

- 公共站本地相对链接检查：`atlas_20261226/index.html`、`experiments/collu_api_stage2/index.html` 缺失本地链接均为 0。
- `site_manifest.json`：版本 `2026-12-29-v17`；29 个非 manifest 文件；逐文件 sha256 与本地一致；缺失/多余 0。
- 线上抓取：独立实验页 HTTP 200，含批准短语、79.375% / H1 成立 / H2 不成立、作者审计待填写和报告链接；Atlas 页面 HTTP 200，含独立实验卡与入口链接。
- 主仓库受保护 533 文件仍 0 变化；旧 398 外层文件仅上述 3 个公共站展示文件变更，其余 395 个不变。

## 5. 边界

本页记录的是**展示层同步**，不是新实验、不是新模型调用、不是人审数据。新页面只展示已保存的阶段二结果；旧结果不重算。仍：探索性、公开代理、小样本、无真人复核、未进核心；作者审计表/5 问/口述未完成。
