# FAQ

### Is this a proof of P=NP?

No. It is a simulation of verification/alignment cost. The phrase “isomorphism collapse” is an engineering metaphor, not a complexity-theory theorem.

### Why 0.85?

In the synthetic model, 0.85 is the analytic timeout boundary at $n=128$, $B=2\times10^6$, $H_0=0.35$. It is not universal.

### Why did the real-data threshold become 0.685?

The threshold was chosen on a training split to reach precision ≥ 0.80 with at least 50 true positives. On the held-out split it gives 85.4% precision but only 0.28% coverage. That is a tradeoff, not a universal optimum.

### What does “false accept” mean here?

A certificate was accepted although the two items have different labels (AG News topics, used as a coarse schema proxy). The conditional false-accept rate is the fraction of accepted pairs that are wrong; the overall rate is the fraction of all pairs that are wrong-accepted.

### Is the A/B split a real cross-dimensional experiment?

No. It is a PCA projection of one 384-d embedding model into 96-d and 128-d spaces, with anchor-based linear alignment. It is a simulation of dimensional mismatch, not two real models.

### Is 5% noise per coordinate or per vector norm?

Per vector norm, per step, by default. Per-coordinate 5% in 384-d would be a much larger perturbation.

### Why is the real percolation $q_c$ so high (73%)?

Because the real high-similarity graph is very sparse: 2,107 edges among 2,000 nodes, mean degree 2.11, base GCC 2.5%. Reaching 80% consensus requires many translator edges in this construction.

### Can I use this in a school / public agency / military unit?

Not without authorization, ethics review, and a data agreement. The repository does not provide legal or ethical clearance. Do not deploy it on personal or sensitive data.

### What is the most useful contribution I can make?

A real dataset with independent task labels, a second embedding model, a real collaboration network, or a measured energy/carbon experiment. Negative results are welcome.

### How do I cite it?

See `CITATION.cff`. Update the author and repository URL before publishing.
