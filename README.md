# CivicConnect 🌍

> **Every Voice Matters. Every Petition Counts.**

Built for HackNorth Polar Edition, AI & ML challenge 1.3, Petition Triage Engine for Citizen Grievances. Citizens can file a private report or invite community support. Officers see departmental work, while administrators handle uncertain matches and verify authority requests.

[Release checks](docs/release.md) | [Architecture and database](docs/api.md) | [Dataset](data/README.md) | [Original project overview](https://github.com/AkshaykumarN-tech/CivicConnect/blob/4fae576145d8543f5d661cdf487a994e87cb106e/README.md)

Use the commands below for this version. The original overview describes an earlier directory layout.

[Requirements audit](docs/audit.md) | [Demo script](docs/demo.md) | [Verification and evaluation](docs/verification.md)

React, Django REST Framework and PostgreSQL prototype for citizen petitions, community discussion and human-reviewed triage. Use fictional data only.

## Local launch with Docker Desktop

With Node 22 and an existing .env file, run `node verify.mjs` from the project folder. It builds and starts the stack, verifies migrations, runs the Django tests against a separate test database, checks the frontend and anonymous session endpoint, and leaves the services running. Use `node verify.mjs --check-only` for configuration validation alone. The administrator creation command below is still needed on first use.

Use a connected machine with a running Docker engine and access to the Docker, npm and Python package registries. From the project root in PowerShell run

```powershell
python setup_env.py
docker compose -f docker-compose.yml -f compose.app.yml up --build -d
docker compose -f docker-compose.yml -f compose.app.yml ps
docker compose -f docker-compose.yml -f compose.app.yml exec api python backend/manage.py createsuperuser
```

The setup script creates a local .env on first use and preserves existing credentials. Enter a unique email when creating the administrator. Visit [CivicConnect](http://127.0.0.1:5173) and use that email to sign in. The full stack keeps PostgreSQL internal at `db:5432`. Only the database-only native setup publishes port 5432 on the host. If images already built and startup failed on that port, run `node verify.mjs --no-build` to retry with the existing images and volumes. Migrations and the six initial departments are applied by the migrate service. The browser uses the web service as a same-origin proxy. The worker needs to stay running.

Use [Authority registration](http://127.0.0.1:5173/register/authority) to request access for one department. The applicant has citizen permissions until approval. In Administration, check the name, designation, office and official email with the department independently. Confirm verification and choose **Approve access** or **Decline**. The applicant can refresh the page to see the decision. Existing officers retain their access. Search by email under Accounts & officer access to manage existing accounts.

### Staff analytics and CSV reports

Open **Overview** as an officer or administrator. Department totals cover all submissions currently visible to that account and use the current department, including transfers. Open cases include pending and in-progress petitions. Choose the overdue threshold in elapsed days. Seven days is the default reporting filter and does not trigger escalation.

Mean resolution time uses submission to first recorded resolution. Cases missing either timestamp are excluded from the mean. Citizens can add a 1–5 rating with written feedback after resolution or closure. Earlier text-only responses remain unrated. Migration 0006 adds the optional rating.

Choose daily, weekly or monthly trends to compare submissions with first resolutions in Indian Standard Time. **Download CSV** exports the department totals and the selected trend series. No petition text, coordinates, individual feedback or account identifiers are exported.

### Optional map pins

Migration 0005 adds optional petition coordinates. Select **Choose on map** and tap, drag or use the arrow keys to centre the target. **Use my location** asks for browser permission and centres the map. Confirm with **Set pin** before saving the draft. Location access requires localhost or HTTPS. An area name alone also works.

The petition owner and authorised staff see the saved pin. Sharing a public pin is a separate opt-in and rounds coordinates to two decimal places. Changing the pin resets that choice. Existing petitions have no inferred coordinates. **View map** displays the filtered list and groups nearby pins. OpenStreetMap receives tile requests for the viewed area only when the map is opened. The public tile service is intended for light usage. Review the [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/) before wider deployment.

### In-app notifications

While signed in, the workspace checks for updates every 15 seconds. Only administrators see pending authority requests and application notifications. The workspace updates roles automatically after approval. Assigned officers see **Assigned to you**. Petition links follow current access permissions, so transferred private cases disappear from the former department's inbox. Use **Unread** to filter or **Mark all as read** to clear the current batch. This feature uses the database and requires migration 0004. It sends no email or SMS.

### Live voice and camera

Under **New petition → Supporting evidence**, select **Record voice** to start the microphone, or **Camera** to take a photo or record a video. Video sound can be switched off. Use localhost or HTTPS and allow access when prompted. Review the result, then attach it or retake it. Cancel discards the current capture. **Choose files** remains available without camera or microphone permission.

Enter the petition title, select visibility and choose **Save & upload**. Audio transcription and image text extraction start after upload. Check the transcript before inserting it into the description. Videos are stored as evidence. The default limits are five attachments and 25 MB per file. Live recordings stop at 118 seconds or near the file limit. Public photo and video sharing includes recorded video sound.

### Language evaluation

Run `node start-media.mjs --translation --evaluate-languages --deploy` to evaluate the installed translation and classification models before deployment. See [evaluation design and results](docs/verification.md#phase-6-urgency-and-language-checks) for the offline alternative and limitations.

### Multi-department petitions

Migration 0007 adds department tasks for new multi-issue reports. The worker checks distinct issues in English or translated text using issue phrases and separate IndicBERT predictions. For example, a leaking drain and a damaged road can qualify Sanitation and Waste Management and Roads and Infrastructure. Each issue must independently predict the matching department with at least 75% confidence or the configured threshold if higher, and a lead of at least 15 percentage points. Low scores are never added together. A place name alone does not trigger extra routing.

Qualifying departments share one petition and its evidence, including for private submissions. Each officer accepts and completes their department task. The petition resolves only after every task is resolved. A returned task remains open for administrator correction. Overall reports count the petition once under its primary department. The dashboard does not measure individual task resolution times. Existing single-department assignments are preserved. Detection depends on recognized phrasing and model scores. The local-model test prints the observed scores for a synthetic drainage and road example.

### Department routing

The worker sends clear predictions directly to active department queues. It uses the configured confidence threshold and requires a lead of at least 15 percentage points over the next prediction. Staffing is independent. The administrator sees departments awaiting staff, and newly approved officers can immediately see existing cases under **Incoming petitions**. Choose **Accept petition** to take responsibility.

Duplicate suggestions require comparable locations. Two map pins must be within 100 metres. Conflicting area names always rule out a match. When either pin is missing, both reports must have the same area after normalization. Locations are taken from the area and map fields only. Migration 0009 applies these rules to older suggestions while retaining review history.

Critical reports alert administrators even when already routed. Critical suggestions conflicting with the classification, uncertain predictions, unsupported language, unavailable departments and returned cases require review. Officers can use **Wrong department?** to return a case with a reason. Only administrators can select another department. Record the reason in the citizen-visible remarks. The worker rechecks eligible older cases every minute and preserves manual decisions.

```powershell
docker compose -f docker-compose.yml -f compose.app.yml logs --tail 50 worker api
docker compose -f docker-compose.yml -f compose.app.yml exec api python backend/manage.py test civic
docker compose -f docker-compose.yml -f compose.app.yml down
```

The default build supports manual routing and rules for severity. Model integrations have additional setup below. An incomplete stage is visible on the review screen. Missing models do not generate substitute predictions.

## Sign in with Google

The sign-in, citizen registration and authority registration pages use the Google Identity Services button. In [Google Auth Platform](https://console.cloud.google.com/auth/clients), select the Web application client and add `http://localhost` and `http://localhost:5173` as authorized JavaScript origins. Add `http://127.0.0.1:5173` if you use that address. Use the same origin throughout sign-in. For an external app in Testing, add your test accounts where required. Use HTTPS for a hosted deployment.

The public client ID defaults to the CivicConnect client in `backend/config/settings.py`. To use another client, set `GOOGLE_CLIENT_ID` in the root .env and recreate the API container. This popup flow needs no client secret, API key or redirect endpoint. Only the Google ID token is submitted to the API. The application stores the Google subject identifier and verified email. It uses Django session cookies for subsequent requests.

- **New citizen** — Open [Sign in](http://localhost:5173/login), choose Continue with Google and check Profile. A new Google account starts with citizen permissions and no local password.
- **Existing account** — Sign in with your password, open Profile, expand Link Google account, enter your current password and select the matching Google email. Sign out and verify that Google opens the same profile and petitions.
- **Authority** — Fill in the name, designation, office and department before choosing Google. The administrator must verify the application before officer access is granted. Existing officers should link from Profile.

The login challenge expires after 15 minutes. Reload the page to refresh it. A disabled account or changed Google email requires administrator review. Automated tests simulate Google responses. Check the actual popup and account selection separately after deployment.

## Native setup

Use Python 3.11 and Node 22. Install FFmpeg and FFprobe on PATH for audio and video, and Tesseract with required language packs on PATH for OCR. Start only the database container for this workflow. Alternatively provision a local PostgreSQL database and login both named civic with the password from .env.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_env.py
docker compose up -d db
.\.venv\Scripts\python.exe backend/manage.py check
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py createsuperuser
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000 --insecure
```

Open two more terminals from the root. Start the worker in one and the client in the other.

```powershell
.\.venv\Scripts\python.exe backend/manage.py worker
```

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

The client builds then serves the production bundle locally. Restart it after editing source. For a database-independent installation check, set SQLITE=1 in .env before native migrations. This is a single-worker development option with limited locking. PostgreSQL is required to validate concurrency. The Docker stack always uses PostgreSQL.

## Data and models

### Automated CPU training on Docker Desktop

From the root with Node 22 and Docker running, use `node start-ml.mjs` to download public checkpoints, train and evaluate. Use `node start-ml.mjs --deploy` to also rebuild the app with the trained classifier and duplicate search after evaluation. Allow several GB of disk space for Docker, model files and checkpoints. CPU training can take time. The first run needs internet for package and model downloads. No Gemini or Hugging Face token is required for these two public checkpoints.

The command uses [IndicBERTv2 MLM-only](https://huggingface.co/ai4bharat/IndicBERTv2-MLM-only) and [Multilingual-E5 Small](https://huggingface.co/intfloat/multilingual-e5-small). It records the source revisions in ml/models, trains the top two BERT layers, pooler and classification head for five epochs and chooses a checkpoint on validation accuracy. Only the download container has network access during the ML workflow. Training reads the synthetic splits and does not use live petitions. Existing untracked model folders are preserved. If using custom snapshots, follow the manual instructions instead.

Use `node start-ml.mjs --check-only` to check configuration, or `--retrain` to deliberately replace a managed checkpoint. A retry reuses a completed checkpoint with matching training and validation hashes. Check ml/evaluation/results.json and matches.csv before using the predictions. The deployment check requires complete results for 72 test reports and 144 test pairs. It does not certify accuracy. Subsequent rebuilds of the core ML stack should use `node verify.mjs --ml`. The default verification command without --ml uses the original app settings.

### Speech, OCR and optional translation

For an existing Docker installation with the trained classifier and E5 files, run `node start-media.mjs --deploy`. This builds the API and worker image, downloads [multilingual Whisper base](https://github.com/openai/whisper) and tests it on synthetic speech. It also reads an English test image and checks the installed English, Tamil, Hindi and Telugu OCR packs. The checks run offline before deployment. Omit --deploy to run the checks alone. Deployment rebuilds the web image and reuses the existing database and migration images. Keep using the media command when updating the backend. Running the core-only launcher later switches off voice support.

For a citizen test, record a report, set a title and visibility, then save and upload. Wait for extraction, copy and correct the transcript, confirm, then submit. An unclear recording can be retried or transcribed manually.

For translation, accept the [IndicTrans2 conditions](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) using your own Hugging Face account. Run `node start-media.mjs --fetch-translation` in an interactive terminal. Paste a [read token](https://huggingface.co/settings/tokens) for the approved account into the hidden prompt only. If HF_TOKEN already exists, the launcher passes it through stdin. Keep it out of chat, .env and the repository. Review the downloaded Python code under ml/models/indictrans before running `node start-media.mjs --translation --deploy`. This mode executes the snapshot's custom model code and prints sample translations for human review. Separate single-language sentences can be translated individually. Uncertain code-switching inside a sentence requires manual review. Mixed cases remain in administrator review.

### Optional external service checks

For the translation deployment, run `node start-media.mjs --translation --deploy --gemini` in PowerShell. Press Enter for [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite). Paste your key only at the hidden prompt. A fictional request goes to Google and may consume quota. Review the result before typing `ENABLE`. This authorizes sending public report titles and descriptions or their translations to Google for staff summaries. Private reports stay local with this setup.

The Docker volume `civicconnect_gemini_settings` stores the key in a file accessible to Docker administrators. Its settings override environment flags. Run `node start-media.mjs --translation --gemini` to repeat setup after deployment or `node start-media.mjs --translation --disable-gemini` to remove the saved key and stop new summaries. Existing summaries remain.

Leave credentials blank for local-only use. With authorized service credentials in .env, rerun the media deployment command to recreate containers with changed settings. Run only the checks you want. The first sends a synthetic sentence and can consume Gemini quota. The second uploads a tiny generated image, checks authenticated retrieval and attempts removal.

```powershell
docker compose -f docker-compose.yml -f compose.app.yml exec -T api python backend/manage.py check_services gemini
docker compose -f docker-compose.yml -f compose.app.yml exec -T api python backend/manage.py check_services cloudinary
```

The Administration page lists AI and media prerequisites and stage results from up to 100 completed or failed jobs. A configured service still needs a successful inference check. Stage success measures execution, not prediction accuracy.

The [synthetic dataset](data/README.md) follows problem 1.3 in the supplied HackNorth slides. The six CSV files are included. Use `python ml/validate.py` to check them or `python ml/baseline.py` to reproduce the [urgency report](ml/evaluation/urgency.html) with Python's standard library. The generator command below is optional.

For native ML use a compatible Python environment and local model snapshots. The command below assumes the approved IndicBERT base is stored in ml/models/base. Training saves the best validation checkpoint. Use absolute paths in .env, including for the trained classifier. Use /app/ml/models/... in containers.

```powershell
.\.venv\Scripts\python.exe -m pip install -r ml/requirements.txt
.\.venv\Scripts\python.exe ml/generate.py
$env:INDICBERT_BASE=(Resolve-Path ml/models/base).Path
.\.venv\Scripts\python.exe ml/train.py
.\.venv\Scripts\python.exe ml/evaluate.py
```

| Setting | Purpose |
|---|---|
| INDICBERT_PATH | Fine-tuned sequence classifier directory with the six supplied labels |
| INDICTRANS_PATH | Reviewed local IndicTrans2 Indic-to-English snapshot. The adapter executes the snapshot's custom Python code, so verify the files first |
| E5_PATH | Local Multilingual-E5 sentence-transformers snapshot. Change the directory when changing model versions |
| GEMINI_API_KEY, GEMINI_MODEL, ALLOW_EXTERNAL_AI | Set all three, with the flag set to 1, only if authorized to send public petition text to Gemini. Summaries stay in the staff view |
| ALLOW_PRIVATE_AI | Default 0. Sending private petition text to Gemini requires separate authorization and both AI flags set to 1 |
| WHISPER_MODEL | Optional local multilingual Whisper weights file for speech recognition. Leave empty for manual transcript entry |
| OCR_LANG | Tesseract languages such as eng+tam+hin+tel |
| CLOUDINARY_URL | Optional server credential for authenticated raw storage. Blank uses private local storage behind authenticated views |
| ML | Set to 1 when building containers to install the larger optional ML dependencies |

Restart the worker after changing settings. Model loading is lazy. Use the review page to retry failed stages. Staff can adjust thresholds after initial setup. The classification model suggests a queue, and the officer confirms the actual assignment.

### Docker training option

Place the reviewed IndicBERT base and Multilingual-E5 snapshots under `ml/models/base` and `ml/models/e5`. Run these commands from the repository root. The image build downloads packages. The training container itself runs offline with read-only data and no service credentials. The training command writes to `ml/models/indicbert`. Evaluation writes to `ml/evaluation`.

```powershell
docker compose -f compose.ml.yml build training
docker compose -f compose.ml.yml run --rm training ml/validate.py
docker compose -f compose.ml.yml run --rm training ml/train.py
docker compose -f compose.ml.yml run --rm training ml/evaluate.py
```

For deployment, set `ML=1`, `INDICBERT_PATH=/app/ml/models/indicbert` and `E5_PATH=/app/ml/models/e5` in the application .env, then run `node verify.mjs`. The training container does not modify the running service. Only set IndicTrans2 and Whisper paths if their separate model files are present. Leave external AI disabled unless sending petition text to Gemini is authorized.

## Tests

Run `node test-e2e.mjs` from the project root with Docker Desktop running. The first run downloads Playwright and Chromium. Each run creates a separate Compose project with temporary PostgreSQL data, evidence storage and an administrator. It publishes no ports and removes the test stack on exit. This suite uses manual routing with ML disabled and simulated camera and microphone devices. It also checks that a newly approved officer can handle an earlier private petition through resolution and citizen feedback.

Use `node test-e2e.mjs --phase8` to include npm audit of the frontend build stage and Django tests against temporary PostgreSQL. All three exit codes should be zero. Model-dependent tests require the separate media deployment. Use `node test-e2e.mjs --check-only` to validate the Compose file without starting services. For a read-only check of the app already running on port 5173, run `node tests/live-smoke.mjs`.

The following commands are for local development. PostgreSQL tests require permission to create a test database. Only run `test:local` against a disposable app on port 5173 because it creates accounts and petitions. Set TEST_ADMIN_EMAIL and TEST_ADMIN_PASSWORD to include the staff remark test.

```powershell
python -m unittest discover -s tests -v
.\.venv\Scripts\python.exe backend/manage.py test civic
cd frontend
npm.cmd run build
npm.cmd run smoke
npx.cmd playwright install chromium
npm.cmd run test:local
```

See [verification and evaluation](docs/verification.md), [architecture and API](docs/api.md), [demo](docs/demo.md) and [implementation plan](docs/plan.md).

## Limits

This is a hackathon prototype. Keep it on loopback. Before any real deployment, replace development servers, require HTTPS, configure trusted hosts, shared rate limiting and storage retention, isolate media decoders, add malware scanning, review personal data handling and test object permissions against PostgreSQL. Public text checks only catch common contact patterns. Explicitly shared images and videos can contain private details and metadata. Local .env and private files may be synchronized by OneDrive even if Git ignores them. Do not share those files.
