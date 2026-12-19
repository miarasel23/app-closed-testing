# AppTestHub — Android Automated Testing & Closed Testing Management Platform

AppTestHub is a production-ready SaaS platform for Android developers and QA teams to run automated Android tests (via ADB & Appium UIAutomator2), manage real human testers for Google Play closed testing campaigns, monitor executions in real time with Socket.IO, and generate PDF/JSON test reports.

> **Policy & Integrity Guarantee:** AppTestHub never generates fake Google Play tester opt-ins, simulated test results, or artificial engagement. Google Play Console remains the authoritative source for official closed testing eligibility and release status.

## Architecture

- **Frontend (`frontend/`)**: Next.js 15+, React 19, TypeScript, Tailwind CSS, Zustand, Recharts, Socket.IO Client
- **Backend (`backend/`)**: Python FastAPI, SQLAlchemy 2.0, Alembic Migrations, MySQL 8.0 (SQLite supported for local tests), Redis, Celery, Socket.IO, ReportLab (PDF), Androguard (APK inspection)
- **Android Automation (`backend/app/automation/`)**: ADB CLI wrapper, Appium UIAutomator2 scenario runner, Celery worker pipeline
- **Infrastructure (`infra/`, `docker-compose.yml`)**: Docker Compose, Nginx reverse proxy, Supervisor process configs

## Local Installation Guide

### 1. Backend Setup
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your MySQL / Redis credentials (or use sqlite:///./apptesthub_dev.db for quick local start)
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API interactive documentation is available at `http://localhost:8000/api/docs`.

### 2. Celery Worker & Appium (for Android Automation)
```bash
cd backend
source .venv/bin/activate
celery -A app.automation.celery_app:celery_app worker --loglevel=info
```
Ensure `adb` and an Android emulator or physical USB-debugging device are connected (`adb devices`), and Appium 2 (`appium --allow-insecure adb_shell`) is running on port `4723` for UIAutomator2 scenario execution.

### 3. Frontend Setup
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Open `http://localhost:3000`.

### 4. Running Automated Tests
```bash
cd backend
.venv/bin/pytest -v
```

## Production Deployment Guide (Ubuntu VPS + CloudPanel + Nginx)

1. Provision MySQL 8.0 database `apptesthub` and Redis server on your Ubuntu VPS.
2. Clone the repository to `/opt/apptesthub`, create `backend/.env` and `frontend/.env.local` with production URLs and a strong `SECRET_KEY`.
3. Run database migrations: `cd /opt/apptesthub/backend && .venv/bin/alembic upgrade head`.
4. Build the Next.js frontend: `cd /opt/apptesthub/frontend && npm ci && npm run build`.
5. Install Supervisor config from `infra/supervisor/apptesthub.conf` and reload `supervisorctl`.
6. Configure Nginx / CloudPanel vhost using `infra/nginx/apptesthub.conf` with SSL/HTTPS via Let's Encrypt.
