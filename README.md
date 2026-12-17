# CivicConnect 🌍
### AI-Powered Multimodal Civic Grievance & Petition Platform

> **Every Voice Matters. Every Petition Counts.**


**CivicConnect** is an AI-powered civic grievance and petition management platform that connects citizens with government departments through intelligent petition processing, community engagement, and transparent resolution tracking.

Developed for **HackNorth: Polar Edition — Track 01: AI & ML, Problem Statement 1.3: Petition Triage Engine for Citizen Grievances.**

---

## 📌 About CivicConnect

Traditional grievance management systems often function as basic complaint registration portals, offering limited citizen engagement, manual complaint categorization, and insufficient transparency in the resolution process.

CivicConnect addresses these challenges by combining a **social-media-inspired citizen community platform** with an **AI-powered petition triage and government officer management system**.

Citizens can submit petitions through text, voice, images, videos, and documents. They can choose whether their petitions are public or private, interact with community issues, and track their petition status.

On the government side, AI-assisted processing helps officers understand, categorize, prioritize, identify potential duplicates, and route petitions to the appropriate departments.

## 💡 What Makes CivicConnect Different?

CivicConnect is not just another web-based grievance registration application.

It brings together three important capabilities:

1. **Community-Driven Civic Engagement:** A social-media-inspired feed where citizens can publish public petitions, support issues, comment, and follow civic developments.
2. **Multimodal Petition Intelligence:** AI-assisted processing of text and supported media submissions, with language processing, classification, urgency assessment, and duplicate detection.
3. **Transparent Government Workflow:** A dedicated officer dashboard for petition verification, assignment, status updates, and resolution tracking.

The platform combines citizen participation with structured government-level grievance management.

---

## ✨ Key Features

### 👥 1. Citizen Community Platform

- Social-media-inspired public community feed.
- Public petition publishing.
- Anonymized citizen handles.
- Community support and comments.
- Search, filtering, and trending civic issues.
- Department and urgency-based discovery.
- Petition status tracking.
- Content reporting and moderation.

### 📝 2. Multimodal Petition Submission

Citizens can submit grievances using different formats:

| Submission Type | Functionality |
|---|---|
| Text | Direct petition creation |
| Voice | Audio recording/upload with editable transcript confirmation |
| Images | Multiple image attachments and previews |
| Videos | Video evidence uploads and previews |
| Documents | PDF/document attachments with supported text extraction |

Original media evidence is retained through authenticated media storage.

### 🤖 3. AI-Powered Petition Triage

CivicConnect uses specialized AI components to assist petition processing.

| AI Component | Purpose |
|---|---|
| Department Classification | Identifies the relevant government department |
| Urgency Assessment | Evaluates the severity of reported civic issues |
| Semantic Duplicate Detection | Identifies potentially repeated complaints |
| Language Detection | Recognizes supported Indian languages and code-mixed text |
| Language Translation | Converts supported Indian-language petitions into English |
| Petition Summarization | Generates concise summaries for officers |
| Routing Recommendation | Suggests the appropriate department |

**Supported departments:**
- Water Supply
- Roads & Infrastructure
- Electricity
- Sanitation & Waste Management
- Public Health
- Police & Public Safety

AI outputs serve as decision-support recommendations. Authorized government officers retain final decision-making authority.

### 🌐 4. Multilingual Support

CivicConnect is designed to handle petitions in:

- English
- Tamil
- Hindi
- Telugu
- Romanized and code-mixed language inputs

The system preserves the original petition text while supporting translation and normalization.

### 🔍 5. Semantic Duplicate Detection

Instead of relying only on exact keyword matching, CivicConnect uses multilingual sentence embeddings to identify complaints with similar meanings.

For example:

- "There is a huge pothole near Gandhi Road."
- "The road near Gandhi Road has a large damaged section."

Both complaints may refer to the same civic issue despite using different words.

Potential duplicate matches are presented for officer verification. The system does not automatically merge petitions.

### 🏛️ 6. Government Officer Dashboard

Government officers can:

- View incoming and assigned petitions.
- Access department-specific petition queues.
- Review AI-generated summaries and classifications.
- Verify or override department recommendations.
- Review urgency assessments.
- Confirm or reject duplicate suggestions.
- Update petition status with remarks.
- Monitor department-level statistics and analytics.

### 🔐 7. Public and Private Petition Visibility

Citizens have explicit control over petition visibility.

**PUBLIC**
- Appears in the community feed.
- Can be discovered through public search.
- Supports community engagement.

**PRIVATE**
- Accessible only to the petition owner and authorized government personnel.
- Excluded from public feeds and public search.
- Protected through backend access-control enforcement.

### 🔔 8. Petition Tracking and Notifications

Citizens can monitor petition progress through a structured lifecycle:

`DRAFT → SUBMITTED → PROCESSING → UNDER_REVIEW → ASSIGNED → IN_PROGRESS → AWAITING_INFORMATION → RESOLVED → CLOSED`

Rejected petitions are also supported through validated status transitions.

Notifications and status history provide transparency throughout the process.

### ⚙️ 9. Administrator Dashboard

Administrators can manage:

- Citizen and officer accounts.
- Government departments.
- Officer provisioning and assignments.
- AI processing jobs.
- Evaluation metrics and system telemetry.
- Audit logs.
- Platform activity and analytics.

---

## 🧠 AI Models & Machine Learning

CivicConnect integrates pretrained AI models and project-specific machine learning components.

| Model / Technology | Application |
|---|---|
| IndicBERT | Indian-language representation and classification experiments |
| IndicTrans2 | Indian-language to English translation |
| Multilingual-E5-small | Semantic embeddings and duplicate detection |
| TF-IDF + Logistic Regression | Baseline department classification |
| Severity-grounded urgency scorer | Evidence-based urgency assessment |
| Google Gemini API | Structured summarization and supported multimodal extraction |
| ASR Adapter | Voice transcription integration |

### AI Processing Workflow

```text
              CITIZEN PETITION
                     |
                     v
              MULTIMODAL INTAKE
                     |
                     v
             MEDIA PROCESSING
                     |
                     v
             LANGUAGE PROCESSING
                     |
          +----------+-----------+
          |                      |
          v                      v
    DEPARTMENT              URGENCY
  CLASSIFICATION            ASSESSMENT
          |                      |
          +----------+-----------+
                     |
                     v
            DUPLICATE DETECTION
                     |
                     v
             PETITION SUMMARY
                     |
                     v
            ROUTING RECOMMENDATION
                     |
                     v
             HUMAN OFFICER REVIEW
                     |
                     v
            PETITION ASSIGNMENT
                     |
                     v
           STATUS & NOTIFICATIONS
                     |
                     v
             CITIZEN TRACKING
```

### Stateful Multi-Agent Orchestration

CivicConnect incorporates a 10-agent orchestration architecture:

1. Petition Intake Agent
2. Media Processing Agent
3. Language Processing Agent
4. Classification Agent
5. Urgency Assessment Agent
6. Duplicate Detection Agent
7. Summarization Agent
8. Routing Recommendation Agent
9. Notification Agent
10. Monitoring and Audit Agent

The orchestrator coordinates processing steps with retry tracking, idempotency, monitoring, and human-in-the-loop safeguards.

---

## 📊 Dataset & Model Evaluation

CivicConnect uses a project-generated synthetic dataset for training and evaluating its petition-processing components.

**Dataset Overview**

- 360 synthetic petitions.
- 6 government department categories.
- 4 urgency categories.
- English, Tamil, Hindi, Telugu, and code-mixed examples.
- 44 duplicate and hard-negative pairs.
- Train, validation, and test splits grouped by duplicate identifiers to prevent data leakage.

### Reported Held-Out Evaluation Results

| Component | Metric | Result |
|---|---|---:|
| Department Classification | Accuracy | 98.31% |
| Department Classification | Macro F1 | 0.9823 |
| Urgency Assessment | Accuracy | 93.22% |
| Urgency Assessment | Macro F1 | 0.9253 |
| Duplicate Detection | Precision | 0.4318 |
| Duplicate Detection | Recall | 1.0000 |
| Duplicate Detection | F1 Score | 0.6032 |

These metrics are based on the project's synthetic held-out evaluation set and are not guarantees of real-world performance.

Detailed evaluation reports and error analysis are available in `ml/evaluation/`.

---

## 🛠️ Technology Stack

### Frontend
- React.js
- Tailwind CSS
- React Router
- Axios
- Recharts
- Lucide React

### Backend
- Python
- Django
- Django REST Framework
- SimpleJWT
- drf-spectacular

### Database & Storage
- PostgreSQL
- SQLite fallback for local development
- Docker Compose
- Authenticated local media storage
- Optional Cloudinary integration

### AI & Machine Learning
- Python
- Pandas
- NumPy
- Scikit-learn
- PyTorch
- Hugging Face Transformers
- Sentence Transformers
- Google Gemini API

---

## 🏗️ Project Architecture

```text
CivicConnect/
│
├── backend/
│   ├── config/
│   ├── apps/
│   │   ├── accounts/
│   │   ├── departments/
│   │   ├── petitions/
│   │   ├── media_vault/
│   │   ├── ai_engine/
│   │   ├── agent_orchestrator/
│   │   ├── community/
│   │   ├── notifications/
│   │   ├── analytics/
│   │   └── audit/
│   ├── tests/
│   └── manage.py
│
├── frontend/
│   └── src/
│
├── ml/
│   ├── data/
│   ├── models/
│   ├── training/
│   ├── evaluation/
│   ├── embeddings/
│   ├── preprocessing/
│   └── scripts/
│
├── docs/
│   ├── architecture/
│   ├── api/
│   └── dataset/
│
├── tests/
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.11 or a compatible project-supported version.
- Node.js and npm.
- PostgreSQL or Docker Desktop.
- Git.

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd civicconnect
```

### 2. Configure Environment Variables

```powershell
copy .env.example .env
```

Configure database credentials and optional external-service credentials in `.env`.

```env
USE_SQLITE_FALLBACK=True

HF_TOKEN=your_huggingface_token
GEMINI_API_KEY=your_gemini_api_key
```

Keep your `.env` file private. Never commit API keys or tokens to GitHub.

### 3. Backend Setup

```powershell
cd backend

python -m venv .venv

.venv\Scripts\activate

pip install -r requirements.txt
```

### 4. Generate the Synthetic Dataset

```powershell
python ..\ml\scripts\generate_synthetic_dataset.py
```

### 5. Train and Evaluate Baseline Models

```powershell
python ..\ml\training\train_classifier.py

python ..\ml\evaluation\evaluate_models.py
```

### 6. Database Migrations

```powershell
python manage.py migrate

python manage.py seed_demo_data
```

### 7. Start the Backend

```powershell
python manage.py runserver
```

Backend: `http://127.0.0.1:8000/`

API Documentation: `http://127.0.0.1:8000/api/docs/`

### 8. Frontend Setup

Open a new terminal:

```powershell
cd frontend

npm install

npm run dev
```

Frontend: `http://127.0.0.1:5173/`

### 9. Run Tests

Backend:

```powershell
cd backend
pytest -v
```

Frontend:

```powershell
cd frontend
npm test
npm run build
```

For PostgreSQL, start Docker Desktop, run `docker compose up -d`, set `USE_SQLITE_FALLBACK=False`, and apply migrations.

---

## 🔑 External Model & API Requirements

Some AI capabilities require external credentials or additional dependencies.

| Dependency | Purpose |
|---|---|
| Hugging Face `HF_TOKEN` | Access gated IndicBERT and IndicTrans2 repositories after account approval |
| `GEMINI_API_KEY` | Activate configured Gemini summarization and supported multimodal features |
| PostgreSQL / Docker | Run the PostgreSQL database configuration |
| Tesseract OCR | Optional local OCR dependency, if configured |

Public models such as Multilingual-E5-small generally do not require a Hugging Face token.

When external models or services are unavailable, the application uses its configured fallback implementations where supported.

## 🔐 Security & Privacy

CivicConnect incorporates:

- Role-Based Access Control.
- JWT authentication.
- Department-scoped officer permissions.
- Public/private petition isolation.
- Protected media downloads.
- File type and content validation.
- SHA-256 file checksum validation.
- Audit logging.
- Idempotent notification handling.
- Human verification of AI recommendations.

---

## 🧪 Testing & Verification

The reported project verification includes:

- Backend automated tests: 7/7 passed.
- Frontend automated tests: 4/4 passed.
- Vite production build completed successfully.
- Synthetic dataset generation and held-out evaluation.

PostgreSQL deployment and external AI service execution should be verified separately in the target environment.

---

## 🔮 Future Enhancements

- Complete gated IndicBERT and IndicTrans2 model activation.
- Expand multilingual voice transcription.
- Improve semantic duplicate-detection precision.
- Complete image understanding and scanned-document OCR.
- Add video-frame-based evidence analysis.
- Validate PostgreSQL deployment.
- Expand evaluation using larger and more diverse datasets.
- Improve real-time petition tracking and analytics.

---

## 🌟 Our Vision

CivicConnect aims to transform civic grievance management from a simple complaint registration process into a more accessible, intelligent, community-driven, and transparent system.

By connecting citizens, AI-assisted petition intelligence, and government officers in one platform, CivicConnect aims to ensure that every grievance receives attention and every petition has a path toward resolution.

> **Every Voice Matters. Every Petition Counts.**

---

**Built with ❤️ for HackNorth: Polar Edition.**
