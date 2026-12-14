# Annotated literature notes (starter)

These are working notes, not a final literature review. Each entry says what the paper gives us and how it challenges our claim.

## 1. Zhang, Zhao & LeCun (2015) — AG News

- **What it is**: character-level CNN benchmark; introduces/uses AG News, 4 topic classes.
- **Why it matters**: our real-data distribution comes from this dataset; the 4 topics are a coarse label.
- **Challenge**: topic labels are not task-schema labels. A “same topic” pair can still require different verification rules.

## 2. Reimers & Gurevych (2019) — Sentence-BERT

- **What it is**: Siamese BERT sentence embeddings; cosine similarity for semantic textual similarity.
- **Why it matters**: justifies using normalized sentence embeddings and cosine as a baseline.
- **Challenge**: STS similarity is not schema equivalence; high cosine can be paraphrase, entailment, or shared topic.

## 3. Charikar (2002) — similarity estimation / LSH

- **What it is**: random-hyperplane hashing for cosine similarity; collision probability depends on angle.
- **Why it matters**: our LSH mapping certificate is a direct application.
- **Challenge**: LSH collision is a *retrieval* event, not a correctness certificate; a collision can retrieve a wrong mapping.

## 4. Rahm & Bernstein (2001) — schema matching survey

- **What it is**: taxonomy of schema/ontology matching approaches.
- **Why it matters**: our “same schema” problem is a schema-matching problem, not a text-similarity problem.
- **Challenge**: schema matching needs structural/constraint evidence; cosine-only matching is a weak baseline.

## 5. Newman (2001) — scientific collaboration networks

- **What it is**: empirical network analysis; giant component and collaboration structure.
- **Why it matters**: provides a baseline for percolation on real networks.
- **Challenge**: our AG News similarity graph is not a collaboration network; q_c ≈73% is specific to our graph construction.

## 6. Kornblith et al. (2019) — CKA

- **What it is**: similarity index for neural network representations.
- **Why it matters**: gives a more principled representation-similarity measure than raw cosine.
- **Challenge**: representation similarity does not imply functional/task equivalence; our results reinforce this.

## 7. Lewis et al. (2020) — RAG

- **What it is**: retrieval-augmented generation.
- **Why it matters**: semantic reuse in RAG depends on retrieval quality; our threshold/coverage metrics apply.
- **Challenge**: retrieval recall is not answer correctness; a high-similarity passage can still be the wrong evidence.

## 8. Crawford (2021) — *Atlas of AI*

- **What it is**: political economy of AI as extraction of data, labor, and planetary resources.
- **Why it matters**: frames data/compute/models as means of production, not neutral tools.
- **Challenge**: our simulation measures technical cost, not ownership or distribution; it cannot support a political conclusion by itself.

## 9. Eubanks (2018) — *Automating Inequality*

- **What it is**: ethnographic study of automated public-service systems and their errors.
- **Why it matters**: motivates conditional error auditing and appeal rights.
- **Challenge**: a low overall error rate can hide concentrated harm; our conditional false-accept metric is a start, not a full harm analysis.

## 10. Bang (2023) — GPTCache / semantic caching

- **What it is**: open-source semantic cache for LLM applications.
- **Why it matters**: real-world use case for similarity-threshold reuse.
- **Challenge**: cache hit rate and cost savings depend on domain repetition; general cross-domain coverage may be too low, as our AG News result suggests. **Verify bibliographic details before citing.**

---

## How to use these notes

For each paper, answer four questions:

1. What problem does it solve?
2. What is its unit of analysis?
3. What metric does it use?
4. What would falsify it?

Then write one paragraph:

> “Our work differs from X in that we measure [metric] on [data] under [condition]; unlike X, we report [negative result/limitation].”

That paragraph is more valuable than a long list of citations.
