# Architecture and API

### Google sign-in

`GET /api/session/?google=1` returns the public client ID and a short-lived signed nonce bound to the browser's CSRF cookie. The Google button sends the nonce to Google. Submit its credential to `POST /api/session/` with the CSRF header and one of these modes.

| Mode | Required fields beyond credential | Result |
|---|---|---|
| google | None | Sign in by Google subject or create a citizen |
| google_authority | full_name, designation, office, department | Create a pending application with citizen access |
| google_link | password and authenticated session | Attach the matching Google identity to the current account |

Django checks the signature, audience, issuer, expiry, nonce and verified email. Access permissions come from the local account. A matching email alone never signs a user into an existing password account. A verification service outage returns 503.

```mermaid
flowchart LR
  R[React and Axios] --> P[Same origin proxy]
  P --> D[Django REST Framework]
  D --> A[Sessions and role checks]
  A --> B[(PostgreSQL)]
  A --> C[Authorized evidence storage]
  B --> W[Durable background jobs]
  W --> T[OCR and speech]
  T --> B
  W --> L[Language and translation]
  L --> I[IndicBERT and urgency]
  L --> E[E5 nearest neighbours]
  L -->|Public and enabled| G[Gemini]
  I --> H[Human review queue]
  E --> H
  G --> H
  H --> B
  B --> N[Notifications and history]
  B --> F[Public feed projection]
```

## Database relationships

This diagram shows the main records. [Django models](../backend/civic/models.py) and [migrations](../backend/civic/migrations/) define the full schema.

```mermaid
erDiagram
    USER ||--o| AUTHORITY_REQUEST : submits
    DEPARTMENT ||--o{ AUTHORITY_REQUEST : receives
    USER ||--o| OFFICER_PROFILE : holds
    OFFICER_PROFILE }o--o{ DEPARTMENT : serves
    USER ||--o{ PETITION : owns
    DEPARTMENT o|--o{ PETITION : leads
    PETITION ||--o{ PETITION_MEDIA : includes
    PETITION ||--o| AI_PROCESSING_JOB : queues
    PETITION ||--o| PETITION_CLASSIFICATION : receives
    PETITION ||--o| URGENCY_ASSESSMENT : receives
    PETITION ||--o| PETITION_EMBEDDING : stores
    PETITION ||--o{ DUPLICATE_MATCH : source
    PETITION ||--o{ DUPLICATE_MATCH : candidate
    PETITION ||--o{ DEPARTMENT_TASK : splits
    DEPARTMENT ||--o{ DEPARTMENT_TASK : handles
    PETITION ||--o{ PETITION_STATUS_HISTORY : records
    PETITION ||--o{ COMMUNITY_COMMENT : receives
    PETITION ||--o{ COMMUNITY_INTERACTION : receives
    USER ||--o{ NOTIFICATION : receives
    PETITION o|--o{ NOTIFICATION : concerns
```

The project groups related tables in a single Django app to keep the custom user and petition foreign keys in one migration graph. UUID users own UUID petitions. A petition has many media objects, actions and timeline entries and at most one current job, classification, assessment and embedding. Unique constraints deduplicate support, file hashes, matches and notification events. A check constraint requires explicit visibility. Row access is enforced by scoped ORM queries. PostgreSQL row-level security is not configured. Direct database access is privileged.

Every path below starts with /api/ and ends with a slash. GET session/ first to obtain the csrf cookie. Send session cookies and X-CSRFToken on writes, refreshing the header after login. The proxy keeps CORS closed. Most writes accept JSON.

| Endpoint | Behavior |
|---|---|
| GET or POST session/ | Current profile or empty object. POST mode register or login with email and password. Mode authority also requires full_name, designation, office and a department ID. The account retains citizen permissions until approved. Modes refresh and logout rotate or end a session |
| GET departments/ | List routing choices |
| GET petitions/ | Own drafts and cases for citizens, scoped submitted queue for staff |
| POST petitions/ | Create or save draft using a client-generated UUID id, title, description, visibility PUBLIC or PRIVATE, optional suggestion department ID, location, pin (lat and lng), share_pin, share_location and share_images. Public pins require explicit opt-in and use two decimal places. Include current version on edits |
| GET petitions/{id}/ | Case detail, evidence, processing state, history and feedback. Staff additionally get steps, allowed duplicate matches, next actions and officer options |
| POST petitions/{id}/upload/ | Multipart files with repeated field files. Default maximum five files, 25 MiB each, 120 seconds |
| POST petitions/{id}/evidence/ | Media id and retry or remove set to true before submission |
| GET media/{id}/ | Permission-checked bytes. Public media requires citizen opt-in and image or video type |
| POST petitions/{id}/submit/ | Current version and confirmed=true for attachments. Repeating submission returns the existing case |
| POST petitions/{id}/respond/ | Current version and body for requested information or feedback. Resolution feedback accepts an optional rating from 1 to 5 |
| POST petitions/{id}/review/ | Staff action with current version, op and relevant fields below |
| GET feed/ or feed/{id}/ | Public posts for signed-in citizens. Both list APIs support q, department, urgency, status, location and sort=popular |
| POST feed/{id}/interact/ | op support with boolean value, comment with body, remove with comment ID, report with body and optional comment ID |
| GET or POST inbox/ | List authorized updates. GET with workspace=1 includes the profile. POST an id, or all=true with through set to the latest displayed message ID |
| GET analytics/ | Role-scoped status and distribution counts. Staff analytics include department performance and IST trends. The days parameter accepts 1 to 365 and defaults to 7. Admin also sees job metrics |
| GET or POST manage/ | Admin controls. Operations account, department, settings, moderate, approve and decline. Approval and decline take the application ID. GET includes audit events and reports |

Review operations include assign with officer UUID, transfer with department ID and body, reject_route with body, priority with urgency and body, remark with body, status with next status and body for rejection, resolution or information requests, duplicate with match ID and boolean confirmed, and retry for failed stages. Returning a case to review clears the previous assignee. Transitions run in transactions with row locking. Stale updates return 409. Validation failures return 400. Unauthorized calls return 403 or a scoped 404.

The worker claims jobs with a database lock and retries stale running jobs after 20 minutes. Keep one worker for this prototype. AI processing records stage outcomes and times. A confident prediction routes to an active department even before it has officers. An officer can accept or return the case. Only administrators can transfer it. Critical cases alert administrators.

For shared reports, departments lists all active queues. Case details include tasks with separate IDs and statuses. POST review with op=task, the task ID in task, version and an action of accept, start, resolve, return or redirect. Completion and return require remarks in body. A redirect requires an administrator, a returned task, remarks and a department ID. The final department completion resolves the petition. Jobs never resolve petitions. Supported posts can produce notifications, and support counts have no role in urgency.
