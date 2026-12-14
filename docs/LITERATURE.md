# Literature map (starter)

This is a working map, not a claim of exhaustive review. Each item should be read and annotated before the “what is new here” note is finalized. Entries marked **verify** need a bibliographic check.

## A. Text classification / datasets

1. Zhang, X., Zhao, J., & LeCun, Y. (2015). Character-level convolutional networks for text classification. *NeurIPS*. (AG News)
2. Devlin, J., Chang, M.-W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of deep bidirectional transformers. *NAACL*.

## B. Sentence embeddings / retrieval

3. Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using Siamese BERT-networks. *EMNLP*.
4. Lewis, P., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP. *NeurIPS*.
5. Muennighoff, N., et al. (2023). MTEB: Massive text embedding benchmark. **verify** venue.
6. Kusupati, A., et al. (2022). Matryoshka representation learning. *NeurIPS*.

## C. Similarity search / LSH

7. Indyk, P., & Motwani, R. (1998). Approximate nearest neighbors: Towards removing the curse of dimensionality. *STOC*.
8. Charikar, M. (2002). Similarity estimation techniques from rounding algorithms. *STOC*.
9. Broder, A. (1997). On the resemblance and containment of documents. *Compression and Complexity of Sequences*.
10. Andoni, A., & Indyk, P. (2006). Near-optimal hashing algorithms for approximate nearest neighbor in high dimensions. *FOCS*.

## D. Schema matching / semantic interoperability

11. Rahm, E., & Bernstein, P. A. (2001). A survey of approaches to automatic schema matching. *VLDB Journal*.
12. Doan, A., & Halevy, A. (2005). Semantic integration research in the database community: A brief survey. *AI Magazine*.
13. Koutrika, G., et al. (2020). Data interoperability: A survey. **verify** venue.

## E. Networks / percolation

14. Stauffer, D., & Aharony, A. (1994). *Introduction to Percolation Theory*. Taylor & Francis.
15. Newman, M. E. J. (2001). The structure of scientific collaboration networks. *PNAS*.
16. Watts, D., & Strogatz, S. (1998). Collective dynamics of small-world networks. *Nature*.
17. Barabási, A.-L., & Albert, R. (1999). Emergence of scaling in random networks. *Science*.

## F. Representation similarity

18. Kornblith, S., Norouzi, M., Lee, H., & Hinton, G. (2019). Similarity of neural network representations revisited. *ICML*. (CKA)

## G. Public AI / political economy

19. Crawford, K. (2021). *Atlas of AI*. Yale University Press.
20. Srnicek, N. (2017). *Platform Capitalism*. Polity.
21. Eubanks, V. (2018). *Automating Inequality*. St. Martin’s Press.
22. Noble, S. U. (2018). *Algorithms of Oppression*. NYU Press.
23. Marx, K. (1867). *Capital, Volume I*.
24. Luxemburg, R. (1913). *The Accumulation of Capital*.

## H. Semantic caching / model routing

25. Bang, F. (2023). GPTCache: An open-source semantic cache for LLM applications. **verify**.
26. Ong, I., et al. (2024). RouteLLM: Learning to route LLMs with preference data. **verify**.

## What to extract from each paper

- What problem does it solve?
- What is its unit of analysis?
- What metric does it use?
- What would falsify it?
- How is this repository different / redundant / wrong?

## Positioning statement (draft)

This repository does **not** claim a new theory of complexity or society. It contributes:

1. an explicit operationalization of “isomorphism” as a retrieval + verification cost model;
2. a coupling of threshold calibration, conditional error, index drift, cross-schema translation, and percolation in one testbed;
3. a real-data negative result showing that synthetic thresholds do not transfer;
4. reproducible code and a public data/metrics trail.

That is a modest contribution. It is enough to start a conversation.
