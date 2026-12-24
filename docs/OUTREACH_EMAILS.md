# Outreach emails (English + Chinese notes)

Use **one email at a time**. Do not mass-BCC. Personalize the first line with one of their papers.

## Master email (150–180 words)

**Subject:** A negative result on 0.85 cosine thresholds — request for 20 minutes

Dear Professor [Last Name],

I am an undergraduate in physics education at [University]. I built a simulation of similarity-based verification cost and tested it on AG News with MiniLM embeddings.

The synthetic 0.85 threshold did not transfer: only 0.02% of real pairs exceed 0.85. A calibrated 0.685 threshold gives 85% precision but 0.2815% same-topic recall (140/49,734), with 14.63% conditional false acceptance. The real high-similarity graph has a giant component of 2.5% and its simulated mean GCC only reaches 80% at about 73% translator-node density.

I am not asking for endorsement. I would like to know whether the calibration/coverage analysis is methodologically sound, and which baseline or paper I should read next.

I have attached a one-page summary, a static CSV, and two figures; the code is here: [commit-pinned link].

Would you be willing to give 20 minutes, or point me to the right person?

Best regards,
[Name]
[University / group]
[Email]

---

## 中文对照（不要直接发中文，除非对方是中文母语且你确认）

> 主题：一个关于 0.85 余弦阈值的负结果，想请教 20 分钟  
> 尊敬的 [姓] 老师：  
> 我是 [学校] 物理师范专业本科生。我做了一个“相似度—验证成本”的仿真，并在 AG News + MiniLM 上做了真实数据验证。  
> 合成模型的 0.85 阈值没有迁移到真实数据：真实样本中只有 0.02% 的对超过 0.85；校准到 0.685 后精度 85%，但同主题对召回只有 0.2815%（140/49,734），条件错误接受率 14.63%。真实高相似网络的基础 GCC 只有 2.5%，模拟的平均 GCC 达到 80% 需要约 73% 的翻译节点密度，不是“共识”。  
> 我不是来求背书，而是想请教：这个“高精度/低覆盖”的校准分析，方法上是否站得住？我应该补哪个 baseline 或读哪篇文献？  
> 附一页纸和两张图，代码链接在邮件里。若您方便，能否占用您 20 分钟；不方便的话，能否指点一个方向？  
> 谢谢老师。

---

## If you are leaving campus / returning home

Add one sentence to the local email:

> I will be back in Chengdu after the final exams. If a 15-minute online call is easier, I can do that; if not, I would be glad to meet early next semester.

Chinese:

> 我期末后将回成都。若您方便，能否线上 15 分钟；如果不方便，我下学期初再约。

Do not ask for an in-person meeting in the last week of term. Ask for a **remote 15 minutes** or a **next-semester slot**.

---

## Five personalized opening lines

Use one of these as the second sentence, after “I am an undergraduate…”.

### 1. Sentence embeddings / retrieval

> Your work on [Sentence-BERT / MTEB / representation learning] is directly relevant: I am trying to measure when embedding similarity is enough for *reuse*, not just retrieval.

### 2. Schema matching / data integration

> Your work on [schema matching / semantic integration] shaped my distinction between “similar text” and “same verification rule”; I would value your view on whether my proxy label is defensible.

### 3. Complex networks / percolation

> Your work on [collaboration networks / percolation] is relevant to my result that the real high-similarity graph is highly fragmented (GCC 2.5%, q_c ≈73%); I would like to know if my bridge construction is a fair null model.

### 4. AI evaluation / governance

> Your work on [AI evaluation / public-interest AI] is relevant because I am trying to report conditional error and coverage, not just average accuracy.

### 5. Physics / STEM education

> Your work on [physics education / STEM learning] is relevant because my next step is a small teacher-facing pilot on physics question retrieval, with no student data.

---

## Subject-line variants

- A negative result on 0.85 cosine thresholds — request for 20 minutes
- When does embedding similarity reduce verification cost? A real-data negative result
- Calibration/coverage of semantic reuse: request for a 20-minute critique
- A small real-data test of “isomorphism collapse” — looking for methodological criticism

---

## License and permanent pointer (read before sending)

- v0.3.1 is historically **MIT**. Newly added code on current main is **AGPL-3.0-or-later**; docs are **CC BY 4.0**. The old MIT permissions cannot be revoked.
- Use a **commit-pinned** link in external email, e.g. `https://github.com/qwer-123456-156/isomorphism-collapse/blob/0833cec23a58fd831973b5d58cd7ea9d25e0bde7/README.md` (commit `0833cec2`).
- Attach a static one-page **PDF/CSV** package. Do not make a rotating localhost.run URL the only link or only source; a future commit must not silently change what was cited.

---

## Attachments and links

Attach **one PDF** (the one-pager), a static CSV, and **two figures**. Put the commit-pinned repository link in the body, not as a suspicious zip.

Suggested attachment names:

- `one_pager_en.pdf`
- `fig_real_vs_synthetic.png`
- `fig_real_percolation.png`

Do not attach the whole repository, raw data, or a 100-page manifesto.

---

## Follow-up (7–10 days later)

> Dear Professor [Last Name],  
> I wanted to follow up briefly on my note below. I have since added the [baseline / limitation] you might ask about. If this is not your area, could you point me to a PhD student or postdoc who works on [topic]?  
> Thank you either way.  
> [Name]

Send **at most one** follow-up. If no reply, move on.

---

## Do not

- Do not write “my model changes everything”.
- Do not claim P=NP or “social laws”.
- Do not mention military, class labels, or “绝密” in a first academic email.
- Do not ask for a recommendation letter before they know your work.
- Do not send the same email to 50 professors.
- Do not argue with a critical reply; ask one clarifying question and implement one change.

---

## Tracker

| Date | Person | One specific paper referenced | Ask | Reply | Next |
|---|---|---|---|---|---|
| | | | | | |
| | | | | | |
| | | | | | |

Keep private. Do not publish other people’s replies without consent.
