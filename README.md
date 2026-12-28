# ActionShield

ActionShield is a beginner-friendly, modular foundation for an AI Agent Security and Authorization Framework.

This initial setup provides separate React and FastAPI applications, with placeholder folders for security logic, API routes, database code, models, schemas, components, pages, and frontend services. The complete application is intentionally not implemented yet.

## Technology

- Frontend: React and Vite
- Backend: Python and FastAPI
- Database: SQLite
- Styling: CSS

## Project structure

```text
ActionShield/
├── backend/
│   ├── app/
│   │   ├── api/routes/
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── security/
│   │   └── main.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── App.css
│   └── package.json
└── README.md
```

## Setup

### 1. Backend

From the project root in PowerShell:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

FastAPI runs at `http://localhost:8000`. The interactive API documentation is at `http://localhost:8000/docs`.

Health endpoint:

```text
http://localhost:8000/api/health
```

Security evaluation endpoint:

```text
POST http://localhost:8000/api/security/evaluate
```

## Security engine

The core engine is in `backend/app/security/`. It evaluates an `ActionRequest`
deterministically and always returns one primary decision:

- `ALLOW` - permission is present and no hard or approval rule is triggered.
- `REVIEW` - a sensitive operation requires human approval.
- `BLOCK` - an action is unauthorized or violates a hard security rule.

### Security rules

1. The action and target resource must be specified.
2. The actor permissions must include the requested action and, when resource-specific,
   match the target resource.
3. Deleting protected resources is always blocked. Protected targets include names
   containing `admin`, `authorization`, `credential`, `password`, `policy`,
   `production`, `protected`, `secret`, `security`, or `system`.
4. Confidential data may not be emailed to external domains. The default trusted
   domains are `company.example` and `actionshield.local`.
5. Email actions must have a recipient.
6. Confidential writes and sensitive actions such as delete, send_email, approve,
   grant, and publish require human review.
7. Permission checks run before review decisions, so an action outside permissions
   is blocked rather than sent for approval.
8. Every decision includes an explanation and blocked decisions include safer
   alternatives when available.

### Risk scoring

Every request includes a deterministic `risk` object with a score from 0 to 100,
a risk level, a factor-by-factor breakdown, recipient status, approval requirement,
and permission verification:

- LOW: 0-29
- MEDIUM: 30-59
- HIGH: 60-79
- CRITICAL: 80-100

Risk points:

- Action: read 5, write 20, delete 35, send_email 25, unknown action 15
- Data: public 0, internal 10, confidential 25
- Recipient: internal 10, external 25, missing 15 (email actions only)
- Protected resource: 20
- Permission mismatch: 30
- Human approval required: 15

The final score is capped at 100. Risk is supplemental and cannot override
permission checks or hard security restrictions.

### Trusted permissions

Action requests may include an `actor_permissions` field for compatibility,
but the security engine never uses it. Permissions are resolved by
`backend/app/security/identity.py` from simulated server-side employee/agent
roles. Unknown actors receive no permissions.

### Execution gateway

Every action submitted to `POST /api/gateway/execute` passes through the security
engine before the gateway can dispatch a mock tool:

- `ALLOW`: the mock tool executes immediately.
- `REVIEW`: no tool executes; a pending execution record is created.
- `BLOCK`: no tool executes.

Pending requests can be approved with
`POST /api/gateway/approve/{request_id}`. View one result with
`GET /api/gateway/executions/{request_id}` or list results with
`GET /api/gateway/executions`.

Mock tools are only called by `ExecutionGateway`. There are no public API routes
that invoke mock tools directly.

### Persistent SQLite storage

The backend stores gateway activity in `backend/app/database/actionshield.db`.
The database tables are:

- `action_requests`: request details, final decision, risk, status, and timestamps.
- `security_decisions`: an append-only record of security evaluations.
- `approval_requests`: pending, approved, or rejected approvals with approver and timestamps.
- `audit_logs`: immutable decision and execution events.

Pending approvals are loaded from SQLite when `ExecutionGateway` starts. Approval
attempts re-run the security engine before dispatch. The gateway prevents a second
execution by changing and persisting the request status after approval.

Audit and pending approval endpoints:

```text
GET  /api/gateway/audit
GET  /api/gateway/approvals/pending
POST /api/gateway/approve/{request_id}
POST /api/gateway/reject/{request_id}
```

### Run security tests

From the project root:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
```

### Deployment configuration

The backend supports these environment variables:

- `ACTIONSHIELD_CORS_ORIGINS`: comma-separated Vercel or other frontend origins.
- `ACTIONSHIELD_DATABASE_PATH`: SQLite database file path.
- `ACTIONSHIELD_APPROVER_KEY`: prototype approval secret. It must be set for approvals.
- `ACTIONSHIELD_DEMO_MODE`: set to `true` to seed an empty SQLite database from the committed demo JSON snapshot.

To refresh the committed demo snapshot from the local database:

```powershell
cd backend
python -m app.database.export_demo_data --source app\database\actionshield.db --output app\database\demo_data.json
```

The export utility opens the source database read-only and will refuse to write over the source file.

Example Render start command:

```text
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

### 2. Frontend

Open another PowerShell terminal at the project root:

```powershell
cd frontend
npm install
npm run dev
```

Vite runs at `http://localhost:5173`.
