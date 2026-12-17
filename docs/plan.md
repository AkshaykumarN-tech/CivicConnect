# CivicConnect implementation plan

1. Inventory inputs. Preserve the Word brief. Check the HackNorth PDF and presentation before producing any dataset unless the owner revises the allowed sources. Keep all demonstration records synthetic.
2. Bootstrap a same-origin React client and DRF API. Use Django sessions, CSRF and throttling. Use PostgreSQL for the deployment. Check anonymous access, account creation and department boundaries.
3. Store each citizen's UUID petition as an editable draft. Attach validated evidence before submission, allow text corrections, lock visibility at submission and record transitions transactionally. Test retries and private access.
4. Build a seeded generator, split by issue group and evaluate on held-out groups. Isolate IndicBERT, IndicTrans2, E5 and Gemini behind independent adapters. Provide manual review when offline.
5. Use durable jobs and idempotent stage results. Route uncertain cases to administrators. Keep staff decisions separate from predictions. Verify notification delivery and retry behavior.
6. Build department queues, priority filters, review, handoff, status history, admin controls and query-backed charts. Require reasons and reject stale writes.
7. Build citizen feed, discussion, support, reporting, tracking, inbox and profile. Separate public projections from the case file.
8. Exercise API and UI paths, build client assets, run evaluation where available and document reproduction, service requirements and outstanding checks.
