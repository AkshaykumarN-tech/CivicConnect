# Verification and model evaluation

| Check | Local result |
|---|---|
| React production build | Passed |
| React server-rendered smoke suite | Ten routes passed. No live requests |
| Python source compilation | Passed |
| Local unit suite | Run `python -m unittest discover -s tests` for offline checks including mocked Gemini calls |
| Docker Compose configuration | Five services parsed successfully. Docker warned about inaccessible local client configuration |
| Local frontend server | Read-only checks passed for web, anonymous sessions, CSRF cookie, departments and five protected endpoints. |
| Chromium | Four scenarios passed in the Phase 8 disposable Docker run, including simulated camera and voice. |
| Django on PostgreSQL | 29 passed including duplicate ordering. Two model-dependent tests skipped. |
| Analytics | The live frontend bundles include ratings, department performance, resolution time, overdue counts, trends and CSV export. Anonymous analytics requests returned HTTP 403. Signed-in browser interaction remains unverified. |
| Maps and notifications | Verified that the running frontend bundle includes the pin picker, OpenStreetMap tile URL and bulk read control. Interactive browser checks remain pending. |
| PostgreSQL stack | Voice deployment reported a healthy database and successful HTTP checks |
| Media services | Whisper transcribed synthetic speech with one word error. English OCR passed. Four OCR language packs installed. IndicTrans2 produced four sample translations. Gemini passed a synthetic request. Cloudinary remains unverified |
| Dataset | 360 synthetic petitions and 720 labeled pairs validated and reproduced |

## Phase 6 urgency and language checks

The first Docker evaluation completed 96 normalizations, 87 correct department predictions and 36/36 mixed-input safeguards. At 0.75 the diagnostic selected 37/96 reports, all correct on this sample. The remaining 59 were not automatically selected. The separate drainage example matched Roads at 82.0% but predicted Water Supply at 63.1% for drainage. The partial-routing update sends the unqualified issue to administrator review without granting the proposed department access.

| Language | Department | Selected | Original urgency | Revised urgency on saved text |
|---|---:|---:|---:|---:|
| English | 23/24 | 10/24 | 24/24 | 24/24 |
| Tamil | 21/24 | 8/24 | 11/24 | 23/24 |
| Hindi | 21/24 | 9/24 | 13/24 | 23/24 |
| Telugu | 22/24 | 10/24 | 12/24 | 20/24 |

Run `python ml/phase6.py --replay` against the most recent saved model output. The revised rules were informed by these translations. The [replay](../ml/evaluation/phase6_replay.json) measures regression on known cases only. A new model run replaces the saved translations and baseline for the next replay. Evaluate new scenarios independently before claiming improved general accuracy.

Run `python ml/phase6.py` to regenerate the [offline comparison](../ml/evaluation/phase6_offline.json). On the 72 previously inspected test reports, revised rules recognized 57 correct urgency labels (79.2%) and returned UNKNOWN for 15. Critical recall was 16/18 (88.9%). The two missed critical cases still need human review. The original figures below are preserved. This is regression evidence on known wording, not an independent generalization estimate.

The [evaluation supplement](../data/multilingual_cases.tsv) contains 24 synthetic scenarios covering all six departments at four severity levels, each written in English, Tamil, Hindi and Telugu. These are 96 related texts, with 24 scenarios as the unit of comparison. The texts are author-generated and require fluent review. They do not alter the training or test splits. The English controls exercise the rules and must not be combined with the historical test accuracy.

Run `node start-media.mjs --translation --evaluate-languages --deploy` with reviewed local model files. The diagnostic runs without network access and writes `ml/evaluation/phase6_models.json` before deployment. Check normalization, department and urgency counts out of 24 per language. Inspect failures alongside the predictions. The routing diagnostic uses a fixed 0.75 confidence cutoff and 0.15 margin for comparison. Compare routed_correct with routed to assess precision and routed with total for coverage. It does not reproduce staffing or multi-issue decisions. The 36 additional mixed-input checks cover an English sentence followed by a local-language sentence and an ambiguous same-sentence switch. Both require human review. An offline pass alone does not measure translation quality.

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
