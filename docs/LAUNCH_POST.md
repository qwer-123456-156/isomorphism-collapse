# Launch post (GitHub release / social)

Use one of these as the repository description or a short post. Do not claim more than the data supports.

---

## GitHub repository description (short)

> A synthetic + real-data stress test of similarity-based verification: when does cosine similarity reduce cost, and when does it produce false acceptance? Real-data result: the synthetic 0.85 threshold does not transfer.

## Chinese post (for Zhihu / WeChat / 朋友圈)

> 我做了一个“相似度—验证成本”的仿真，本来想验证“高同构能让验证成本坍缩”。  
> 合成数据里确实成立：0.85 阈值能带来 98% 的成本下降。  
> 但我把真实 AG News 文本用 MiniLM 编码成 384 维后，结论被推翻了：  
> 真实数据里只有 **0.02%** 的样本对超过 0.85；校准到 0.685 后精度 85%，但覆盖率只有 **0.28%**；真实高相似网络的基础 GCC 只有 **2.5%**，达到 80% 共识需要约 **73%** 的翻译节点。  
> 这不是“模型失败”，而是一个边界条件：**相似度不是 Schema 等价；阈值必须校准；跨维翻译和网络共识比想象中贵得多。**  
> 代码、数据、负结果和局限都放在 GitHub 了。我不求你认同，只求一个具体的批评：这个校准/覆盖分析，哪里站不住？  
> [repo link]

## English post

> I built a simulation of “isomorphism collapse”: when two agents look similar enough, verification cost should collapse from search to a polynomial check.  
> It worked on synthetic data: an 0.85 cosine threshold produced a ~98% mean cost reduction.  
> Then I tested it on AG News + MiniLM embeddings (384-d): only **0.02%** of real pairs exceed 0.85. A calibrated 0.685 threshold gives 85% precision but **0.28% coverage**; the real high-similarity graph has a **2.5%** giant component and needs about **73%** translator nodes for 80% consensus.  
> This is not a “failed model”; it is a boundary condition. Similarity is not schema equivalence; thresholds must be calibrated; cross-schema translation and consensus are more expensive than the synthetic benchmark suggested.  
> Code, figures, negative results, and limitations are on GitHub. I am not asking for endorsement — I am asking for one specific criticism: where does the calibration/coverage analysis break?  
> [repo link]

## What not to write

- “P=NP solved.”
- “AI will liberate education/society.”
- “A new era of consensus.”
- “Please endorse my work.”
- “绝密/classified.”

## Suggested tags

`#AIEvaluation` `#RepresentationLearning` `#SemanticInteroperability` `#ComplexNetworks` `#NegativeResults` `#PublicAI`
