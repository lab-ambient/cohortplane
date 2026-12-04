# Public-data reproducibility experiment

Source: Wolberg, W., Mangasarian, O., Street, N., & Street, W. (1993). **Breast Cancer Wisconsin (Diagnostic)**. UCI Machine Learning Repository. [DOI 10.24432/C5DW2B](https://doi.org/10.24432/C5DW2B). License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The dataset contains 569 records derived from cell-nuclei measurements. This experiment uses only mean radius and mean texture, with fixed transforms `(radius - 15) / 10` and `(texture - 20) / 10`. Label 1 corresponds to M; label 0 to B. These features are not ordinary wearable measurements. The platform's table contract is generic, while this example's meaning is explicitly this dataset.

`prepare_wdbc.py` checks the source SHA-256:
`d606af411f3e5be8a317a5a8b652b425aaf0ff38ca683d5327ffff94c3695f4a`.

SHA-256 of `cohortplane-wdbc-v1:<source ID>` determines the simulated site from byte 0 modulo 2 and test membership from byte 1 modulo 4 equal to zero. Site A has 210 training / 87 test records; site B has 196 training / 76 test records. IDs are assigned to one site and split. Fixed transforms use no fitted held-out statistics. Records remain in each node's local file.

A zero-weight, zero-intercept logistic model is evaluated, then trained with six FedAvg rounds, 15 full-batch local epochs per round, learning rate 0.5 and record-count-weighted aggregation. The same held-out records are evaluated once after that fixed recipe. No hyperparameter search was performed on the test results.

| Result | Initial baseline | Trained model |
| --- | ---: | ---: |
| Test records | 163 | 163 |
| Accuracy | 39.88% | 84.05% |
| Brier score | 0.250000 | 0.115935 |
| Log loss | 0.693147 | 0.378108 |
| TP / TN / FP / FN | 65 / 0 / 98 / 0 | 44 / 93 / 5 / 21 |

The initial baseline predicts the positive class at the 0.5 threshold. It is an initialization baseline, not a competitive comparator. This experiment verifies dispatch, training aggregation, model registration and evaluation reproducibility. Two simulated sites from **one dataset** do not establish external-site generalization, clinical utility, fairness, privacy protection or competitive model quality. No confidence intervals or prospective evaluation are claimed.

Reproduce with `uv run python scripts/demo.py --public-data --directory .state/reproduction --port 8789 --inference-port 8792`. Choose unused ports and a new directory. The report includes input hashes, split counts, confusion counts and model/run IDs. Only aggregate metadata and results are included in this repository; downloaded records are kept under ignored local state.
