# Evaluation for 0.3.0

| Hybrid search | v0.2.0 | v0.3.0 |
|---|---:|---:|
| First place on earlier queries | 30/32 | 32/32 |
| Top five on earlier queries | 32/32 | 32/32 |
| First place on challenge queries | 11/16 | 11/16 |
| Top five on challenge queries | 16/16 | 16/16 |

The 32 earlier queries search 24 records. The 16 challenge queries search 32 different records, including distractors with similar words. Each query has one gold record. Scores reflect these authored datasets. Five challenge queries rank the correct item second or third. The exact misses are in `benchmarks/challenge_results.json`.

| Method | Challenge top 1 | Recall@5 | Precision@5 | MRR@5 | nDCG@5 |
|---|---:|---:|---:|---:|---:|
| keyword | 6/16 | 68.8% | 13.8% | 0.521 | 0.564 |
| vector | 12/16 | 100.0% | 20.0% | 0.854 | 0.891 |
| hybrid | 11/16 | 100.0% | 20.0% | 0.812 | 0.860 |
| rrf | 9/16 | 100.0% | 20.0% | 0.750 | 0.814 |
| rerank | 11/16 | 100.0% | 20.0% | 0.812 | 0.860 |

With one labeled relevant record, the maximum possible Precision@5 is 20%. Twelve as-of fact queries returned their exact expected value sets. All three overlapping conflicting intervals were identified. The conflict labels describe structured records with explicit time bounds.

## Local resource costs

| Records | Previous median | Indexed median | Previous DB bytes | Indexed DB bytes |
|---|---:|---:|---:|---:|
| 100 | 1.592 ms | 0.824 ms | 176,128 | 319,488 |
| 500 | 6.830 ms | 1.738 ms | 487,424 | 1,134,592 |
| 1,000 | 14.057 ms | 2.666 ms | 868,352 | 2,162,688 |

Each latency is the median of 15 local queries on generated depot notes at that size, run in the same Linux workspace. The measurements show the extra storage used to make query execution faster. The timing varies with hardware, corpus and simultaneous activity.

## Reproduction

After installing the project, run the following from its root.

```sh
python benchmarks/model_eval.py
python benchmarks/model_eval.py --split challenge
python benchmarks/resources.py
python benchmarks/temporal.py
```

For version comparisons, the same evaluator was run against the installed 0.2.0 and 0.3.0 wheels. The training scripts consume only training and development data. The raw JSON files in `benchmarks/` include the measured results, wheel comparisons and query errors. Timing measurements vary across runs.
