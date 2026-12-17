# CivicConnect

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

Register a separate test account through the site. Sign back in as administrator, open Administration and give the test account a department. Use a third account for citizen activity. The administrator can route incoming unassigned cases to the officer's department with a reason. The officer can then approve and assign a case. No default passwords or sample petitions are installed.

```powershell
docker compose -f docker-compose.yml -f compose.app.yml logs --tail 50 worker api
docker compose -f docker-compose.yml -f compose.app.yml exec api python backend/manage.py test civic
docker compose -f docker-compose.yml -f compose.app.yml down
```

The default build supports manual routing and rules for severity. Model integrations have additional setup below. An incomplete stage is visible on the review screen. Missing models do not generate substitute predictions.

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

For an existing Docker installation with the trained classifier and E5 files, run `node start-media.mjs --deploy`. This builds the API and worker image, downloads [multilingual Whisper base](https://github.com/openai/whisper) and tests it on synthetic speech. It also reads an English test image and checks the installed English, Tamil, Hindi and Telugu OCR packs. The checks run offline before deployment. Omit --deploy to run the checks alone. This workflow uses the existing web, database and migration images. Keep using the media command when updating the backend. Running the core-only launcher later switches off voice support.

For a citizen test, record a report, set a title and visibility, then save and upload. Wait for extraction, copy and correct the transcript, confirm, then submit. An unclear recording can be retried or transcribed manually.

For translation, accept the [IndicTrans2 conditions](https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M) using your own Hugging Face account. Supply a read-only HF_TOKEN in the current terminal environment only. Do not paste it into chat or the repository. Run `node start-media.mjs --fetch-translation` and clear the token with `Remove-Item Env:HF_TOKEN`. Review the downloaded Python code under ml/models/indictrans before running `node start-media.mjs --translation --deploy`. This mode executes the snapshot's custom model code and prints sample translations for human review. Separate single-language sentences can be translated individually. Uncertain code-switching inside a sentence requires manual review. Mixed cases remain in administrator review.

### Optional external service checks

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

Use a disposable database and synthetic accounts. PostgreSQL tests require permission to create a test database. The browser suite creates accounts and posts in the running app. Set TEST_ADMIN_EMAIL and TEST_ADMIN_PASSWORD in the terminal to include the staff test.

```powershell
python -m unittest discover -s tests -v
.\.venv\Scripts\python.exe backend/manage.py test civic
cd frontend
npm.cmd run build
npm.cmd run smoke
npx.cmd playwright install chromium
npm.cmd test
```

See [verification and evaluation](docs/verification.md), [architecture and API](docs/api.md), [demo](docs/demo.md) and [implementation plan](docs/plan.md).

## Limits

This is a hackathon prototype. Keep it on loopback. Before any real deployment, replace development servers, require HTTPS, configure trusted hosts, shared rate limiting and storage retention, isolate media decoders, add malware scanning, review personal data handling and test object permissions against PostgreSQL. Public text checks only catch common contact patterns. Explicitly shared images and videos can contain private details and metadata. Local .env and private files may be synchronized by OneDrive even if Git ignores them. Do not share those files.
