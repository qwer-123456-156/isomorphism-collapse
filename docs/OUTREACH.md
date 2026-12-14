# Outreach protocol

The goal is **not** to find someone famous to endorse the project.  
The goal is to find one person who will spend 20 minutes telling you what is wrong with it.

## 1. Who to contact

Prioritize people who have actually worked on one of these:

- representation similarity / retrieval / sentence embeddings;
- schema matching / semantic interoperability;
- network percolation / complex systems;
- AI evaluation / AI governance / public-interest AI;
- STEM education / teacher AI.

A PhD student or postdoc who reads code is often more useful than a busy famous professor. A professor can escalate later; a postdoc can reproduce now.

## 2. What to send

- one-page PDF (problem, method, 3 results, limitations, one ask);
- two figures;
- repository link;
- one specific question.

Do **not** send:

- a 100-page manifesto;
- “my model changes everything”;
- “please endorse me”;
- political labels or “绝密”;
- unverified claims about P=NP.

## 3. Chinese email template (150–200 words)

> 主题：一个关于 0.85 余弦阈值的负结果，想请教 20 分钟  
> 老师您好，我是物理师范专业本科生。我做了一个“相似度—验证成本”的仿真，并在 AG News + MiniLM 上做了真实数据验证。  
> 结果与合成模型相反：真实数据中只有 0.02% 的样本对超过 0.85；校准到 0.685 后精度 85%，但覆盖率只有 0.28%；真实高相似网络的基础 GCC 只有 2.5%，达到 80% 共识需要约 73% 的翻译节点。  
> 我不是来求背书，而是想请教：这个“高精度/低覆盖”的校准分析，方法上是否站得住？我应该补哪个 baseline 或文献？  
> 附一页纸、两张图和代码链接。若您方便，能否占用您 20 分钟；不方便的话，能否指点一个方向？  
> 谢谢老师。

## 4. English email template

> Subject: A negative result on 0.85 cosine thresholds — request for 20 minutes  
> Dear Professor X,  
> I am an undergraduate in physics education. I built a simulation of similarity-based verification cost and tested it on AG News with MiniLM embeddings.  
> The synthetic 0.85 threshold did not transfer: only 0.02% of real pairs exceed 0.85; a calibrated 0.685 threshold gives 85% precision but 0.28% coverage; the real high-similarity graph has GCC 2.5% and needs ~73% translator nodes for 80% consensus.  
> I am not asking for endorsement. I would like to know whether the calibration/coverage analysis is methodologically sound, and which baseline or paper I should read next.  
> One-page summary, two figures, and code are attached. Would you be willing to give 20 minutes, or point me to the right person?  
> Best regards,  
> [Name]

## 5. Follow-up

- Wait 7–10 days.
- Send one short follow-up: “I added the baseline you might ask about; still happy to hear if this is worth pursuing.”
- If no reply, move on. Do not send more than two messages.
- If they reply with criticism, thank them and implement one change before asking again.

## 6. What counts as progress

| Signal | Meaning |
|---|---|
| “This is not my area, talk to X” | A useful referral |
| “Your metric is wrong because…” | Real progress |
| “I can’t reproduce Figure 2” | Real progress |
| “Send me the repo” | Possible collaboration |
| “Interesting” (and nothing else) | Polite noise |
| “I endorse your theory” | Weak signal unless they reproduce |

## 7. Tracker

| Date | Person/group | Ask | Response | Next |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |

Keep this table in a private file. Do not publish other people’s names or private replies without consent.
