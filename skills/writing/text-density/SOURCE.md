# Sources

The method combines published parts. Two pieces are our own adaptations and are untested as a measure of source texts: merging repeats across the whole source, and W90 (the smallest observed summary budget that keeps 90% of core or all ideas).

| Part | Source | What we take |
|---|---|---|
| Idea units, matched by meaning rather than wording | Pyramid method, Nenkova & Passonneau 2004, https://aclanthology.org/N04-1019/ | Content units; equivalent units in different wording count as one |
| Atomic unit rubric | Atomic content units (RoSE), Liu et al. 2023, https://aclanthology.org/2023.acl-long.228 ; FActScore, Min et al. 2023, https://arxiv.org/abs/2305.14251 | Splitting text into minimal standalone facts |
| Ideas per word | Propositional idea density, Brown et al. 2008 (CPIDR), https://pmc.ncbi.nlm.nih.gov/articles/PMC2423207/ | Density as ideas per word |
| Summary length against what is kept | Rate–distortion framework for summarization, Arda & Yener 2025, https://arxiv.org/abs/2501.13100 | Treating summary length as rate and lost content as distortion |
| Holding length fixed while varying content | Chain of Density, Adams et al. 2023, https://aclanthology.org/2023.newsum-1.7 | Comparing content at a fixed length (CoD holds one length; the budget sweep is ours) |
| LLM claim extraction at book scale | FABLES, Kim et al. 2024, https://arxiv.org/abs/2404.01261 | Evidence that claim-level annotation is workable on book-length material (FABLES annotates claims in generated summaries, not an inventory of the source) |

These methods were built to judge summaries. Here they are pointed at the source text.
