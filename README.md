# OmniControl — Multi-Device Remote Control & Management System

OmniControl is a secure, real-time Multi-Device Remote Control and Management System that lets you connect multiple authorized Android devices and PCs across any Wi-Fi or mobile data network to one central web console and control them **simultaneously (Master Sync Mode)** or **individually**.

## Components

1. **Central Web Dashboard (`frontend/`)**: Next.js, React, Tailwind CSS, Zustand, Socket.IO Client.
   - Central Dashboard (`/dashboard`): Total, online, offline devices, active sessions, groups, and live device cards.
   - Master & Synchronized Control (`/control`): Switch between **All Devices**, **Selected Devices**, and **Single Device** modes; click, swipe, type, launch apps, capture screenshots, sync clipboard, and view live screens.
   - Devices & Groups (`/devices`): Group management, file transfer requests, instant disconnect, and token revocation.
   - Pairing (`/pairing`): Generate 6-digit pairing codes & QR payloads.
   - Activity Logs (`/logs`): Connection, command, and security audit trail.
2. **Backend Control Server (`backend/`)**: FastAPI, WebSockets (`/ws/device/{device_uid}`), Socket.IO, SQLAlchemy + Alembic, JWT + RBAC, WebRTC STUN/TURN ICE config.
3. **Native Android Kotlin Agent (`android-agent/`)**:
   - Explicit 6-digit pairing & per-device token authentication.
   - Outbound `OkHttp` WebSocket foreground service (`RemoteControlService`) with automatic reconnection across Wi-Fi / 4G / 5G network changes.
   - User-consented `AccessibilityService` (`RemoteInputAccessibilityService`) for remote tap, swipe, typing, and navigation.
   - User-consented `MediaProjection` (`ScreenCaptureManager`) for live screen streaming.
4. **PC Agent (`pc-agent/agent.py`)**: Cross-platform Python agent for Windows/macOS/Linux PCs.
5. **Infrastructure (`docker-compose.yml`, `infra/`)**: MySQL 8.0, Redis 7, Coturn STUN/TURN server, Nginx WebSocket/Socket.IO reverse proxy.

## Local Quickstart

```bash
# Backend
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python scripts/create_admin.py --email admin@omnicontrol.io --password "Admin@123456" --role admin
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# Frontend
cd frontend
npm run dev
```

Open http://localhost:3000 (Admin: `admin@omnicontrol.io` / `Admin@123456`).
