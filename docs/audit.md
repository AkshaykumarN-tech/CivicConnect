# CivicConnect requirements audit

Compared the local project with MASTER PROJECT DEVELOPMENT PROMPT.docx and both supplied HackNorth slides for challenge 1.3, Petition Triage Engine for Citizen Grievances. See [release checks](release.md) for current results and outstanding model verification. This is a prototype review. It does not establish production readiness.

## HackNorth acceptance checks

| Requirement | Evidence | Remaining check |
|---|---|---|
| 200+ synthetic records, six departments, intentional repeats | ml/validate.py passed on 360 petitions, 120 groups and 720 pairs. Each of six departments has 60 records. | Use only fictional reports for the demonstration. |
| Department prediction | Saved IndicBERT evaluation reports 65 correct out of 72 held-out reports. | Measure automatic routing coverage separately from top prediction accuracy. |
| Urgency with explanation | Rules recognize 53 of 72 labels correctly, including 13 of 18 critical reports. The new staff overview separates initial evidence from the current priority. | Review unknown and critical results. Five critical examples were missed. |
| One-line summary | Gemini passed a fictional service check. The updated staff screen displays a labeled original excerpt when generation is skipped or fails. | Verify an authorized public report through the worker. An excerpt is not a generated summary. |
| Earlier duplicate candidates | E5 stores reviewable scores. The new ordering fix keeps the earlier report as the reference even when its job finishes later. | The Django retry test passed. Existing stored pairs have not been rewritten. |
| Language handling | IndicTrans2 produced samples. The dataset contains 351 English, six other single-language and three mixed-language records. | Test fresh Tamil, Hindi, Telugu and mixed-language cases with fluent reviewers. No reliable language-specific accuracy estimate yet. |
| Voice, hotspots and updates | Whisper, optional map pins with grouped markers and in-app inbox are implemented. | Simulated recording passed. Check physical devices, mobile map gestures and inbox delivery. Marker grouping is a basic spatial view. |

## Word brief and later requests

| Area | Implementation and limits |
|---|---|
| Roles and authorization | Session authentication, CSRF, role-scoped API queries, authority requests and manual approval. Administrator verification of identity is external. PostgreSQL row-level security is absent. |
| Intake and privacy | UUID drafts, locked visibility on submission, media validation, optional location, transcript editing and separate public projections. The running frontend includes Camera and Record voice. Device access and playback have not been verified here. |
| Routing and resolution | Active department queues, manual exceptions, task-level decisions, timeline and feedback. Multi-issue detection uses English issue patterns on original or translated text. Independent scores must qualify. The passing diagnostic alone cannot prove two departments qualified. |
| Community | Public feed, support, comments and reporting. Support does not change official priority. Test with separate citizen sessions before presenting. |
| Reporting | Role-scoped analytics, rating, aging, trends and CSV. Shared cases count under the primary department. Task-level performance remains separate work. |
| Delivery | [Setup](../README.md), [API and architecture](api.md), [evaluation](verification.md), [demo](demo.md) and browser tests are present. Model weights, local credentials and evidence are excluded from Git. See [release checks](release.md) for verification scope. |

## Checks before a live demonstration

1. Run the translation deployment with the latest code. Verify the duplicate retry test and inspect the actual issue diagnostics. Do not infer multi-department accuracy from a passing test with mocked scores.
2. Use the [demo script](demo.md) with a disposable database. Verify private case, file, inbox and feed isolation from a second account. Test a public case with Gemini only if authorized.
3. Check a real camera and microphone after the passing simulated-device tests.
4. Prioritize evaluation on new independent groups. At 0.84, E5 flagged 66 of 72 negative pairs. At 0.937 it missed 37 of 72 positives. Keep human confirmation and avoid automatic merging. No live thresholds were changed.
5. Before wider use, test restore and clean installation, review access to uploaded evidence, configure HTTPS and retention, and benchmark queue delays and search cost. The prototype uses a single worker and linear embedding comparison.
