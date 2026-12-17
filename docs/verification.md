# Verification and model evaluation

| Check | Local result |
|---|---|
| React production build | Passed |
| React server-rendered smoke suite | Eight routes passed. No live requests |
| Python source compilation | Passed |
| Dependency-free unit suite | Thirteen tests passed with subcases covering language, urgency, transitions, routing, similarity, contact patterns and adapter failures |
| Docker Compose configuration | Five services parsed successfully. Docker warned about inaccessible local client configuration |
| Local frontend server | Returned the built HTML |
| Live browser | Headless Chrome graphics process failed before rendering. Playwright unavailable |
| Django checks, migrations and API tests | Blocked by unavailable Django and package download restrictions |
| PostgreSQL stack | User reported the stack working. Docker access denied in this session |
| Model training, inference, OCR, speech and cloud services | Unverified |
| Dataset | 360 synthetic petitions and 720 labeled pairs validated and reproduced |

## Held-out urgency baseline

[Visual report](../ml/evaluation/urgency.html) · [Predictions](../ml/evaluation/urgency_predictions.csv) · [Metrics](../ml/evaluation/baseline.json)

English urgency rules on original text classified 53 of 72 reports correctly (73.6% accuracy, 84.7% four-class macro F1). The remaining 19 had no recognized severity evidence and returned UNKNOWN. This accounts for 3 low, 6 medium, 5 high and 5 critical reports. The rules recognized 13 of 18 critical reports. Accuracy counts all unknowns as errors. Precision excludes abstentions, so it is misleading in isolation.

The main failure is wording. G040-1 describes concrete falling onto cars, while G100-1 describes patients unable to breathe. Neither phrase matched an explicit hazard pattern. All three monolingual Indian-language test cases were missed without translation. The three mixed cases matched English indicators. The sample is too small to infer multilingual reliability. The priority queue now explicitly includes open unassessed cases for manual review. It does not assign an official severity to them.

Results are correlated within 24 groups. The test cases have now been inspected. Validate future changes on additional unseen groups.

## Saved model run

The saved training hashes match the training and validation CSVs. Epoch 4 first reached 72/72 on validation. On the 72 held-out reports, department classification achieved 65 correct (90.3% accuracy, 90.5% macro F1). All three reports in the G025 road-marking group were missed. Report-level performance is sensitive to repeated wording.

At similarity 0.84, E5 detected all 72 positive test pairs but flagged 66 of 72 negatives. Positive precision was 52.2%. These are candidate matches only. [Metrics](../ml/evaluation/results.json) and [pair scores](../ml/evaluation/matches.csv) are preserved.

Run `docker compose -f compose.ml.yml run --rm --no-deps training ml/calibrate.py` from the root to select a threshold on validation by positive F1, breaking ties by precision then threshold. It writes a separate ml/evaluation/calibration.json showing the original and follow-up test results. It leaves saved metrics and live settings untouched. The test set has already been inspected, so this comparison is exploratory. Apply a reviewed value under Administration → Model settings → Match threshold. Existing candidates are unaffected.

 The unit suite validates rules on small examples and the Django tests use injected adapter results to isolate workflow behavior. Neither establishes real model performance.

Train using the grouped training split. Select checkpoints and thresholds on validation only. Run ml/evaluate.py once on the held-out set. It writes classification reports including per-class precision, recall, F1 and accuracy, confusion matrix plots, inference timing, errors and duplicate pair scores under ml/evaluation. Inspect incorrect pairs and severity errors against the test IDs. Report unavailable models separately. The administration overview computes stage duration totals and complete versus incomplete jobs from the live database. Those totals omit queue time and are not end-to-end latency.

The [calibration run](../ml/evaluation/calibration.json) chose 0.937 on validation (84.7% positive F1). On the previously inspected test pairs it retained 35 of 72 positives and zero false positives. Positive F1 fell from 68.6% to 65.4%. Keep 0.84 for retrieval and use 0.937 as a visual distinction for staff. The intermediate band contained 37 positives and 66 negatives. These pairwise counts do not measure the live top-ten retrieval limit. Recalibrate if the embedding model changes.

Open risks include template reuse, rule-based English severity, unsupported transliteration, incomplete name and address filtering, CPU inference latency, external quotas, stale worker recovery, untested concurrent transfers and storage cleanup after aborted uploads. Validate deployment-specific dependencies and privacy before considering use beyond a synthetic demonstration.
