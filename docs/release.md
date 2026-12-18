# CivicConnect release checks

## What the tests establish

The December 18, 2026 Phase 8 Docker run returned zero for all three checks. The frontend build dependency audit found zero known vulnerabilities with development dependencies omitted. PostgreSQL ran 29 passing Django tests and skipped two model tests. All four Chromium scenarios passed. The media scenario uses simulated devices. An earlier intermittent registration timeout did not recur after adding explicit session and navigation assertions.

The browser workflow covers a private report filed before officer registration. The pending applicant cannot access it. After approval the officer can accept and resolve it, and the citizen can rate the repair. The test uses manual routing. It exercises access control independently of model quality.

Run these commands at the repository root to reproduce the offline and disposable checks.

```powershell
python ml/validate.py
python -m unittest discover -s tests
node --test frontend/tests/*.test.mjs tests/start-ml.test.mjs
node test-e2e.mjs --phase8
```

The offline run passed 45 Python and 11 JavaScript tests. Validation counted 360 synthetic reports, 120 groups and 720 pairs. See [setup](../README.md) for model preparation and [evaluation](verification.md) for scoring limits.

## Final model check

On the prepared machine, the following command rebuilds and updates the local application. It uses the existing database and runs Django tests in a separate test database. Allow time for CPU inference.

```powershell
node start-media.mjs --translation --evaluate-languages --deploy
node tests/live-smoke.mjs
```

Confirm the two tests in [test_local_models.py](../backend/civic/test_local_models.py) actually run. Check the tokenizer comparison, OCR, speech, translation samples and issue scores. A passing score diagnostic can still report a department below threshold. Record both scores before demonstrating parallel routing.

## Five-minute walkthrough

1. **Citizen** — Submit a fictional private report about broken park lights. Show the reference and timeline. Use a separate citizen session to check the feed and direct link.
2. **Administrator** — Verify a synthetic Electricity applicant. Inspect the prediction and urgency rationale. Explain any manual routing exception before assigning it.
3. **Officer** — Open Incoming petitions, accept the case, start work and resolve it with a visible remark. Return to the owner to show the update and submit a rating.
4. **Community** — Submit a separate public pothole report. Show support from the second citizen and inspect any earlier duplicate candidate. Only demonstrate Gemini with authorized fictional public text. Identify an excerpt as an excerpt.
5. **Evidence** — Show department results and the [extended demo](demo.md). Explain the coverage limits below.

## Decision limits

The [saved multilingual evaluation](../ml/evaluation/phase6_models.json) contains 96 controlled cases. Department predictions matched 87 labels. Only 37 cases qualified for automatic routing and all 37 matched. Urgency matched 90 labels. These are controlled examples with repeated scenarios. Real-world accuracy remains unknown.

The earlier drainage and road example qualified for Roads alone. Sanitation was predicted as Water Supply at 63.1%. Keep the matching threshold and human review until both issues independently qualify. E5 suggests candidates for review and never justifies automatic merging on its own.

This release is for a local demonstration. Record the final model run separately. Physical device checks, fluent language review, backup restoration and production hardening remain outstanding.
