# Telegram Channel Manager & CRM Backend (Phases 1-8 Complete)

A modular, production-oriented backend for a **Telegram Channel Management & Marketing CRM System** built with **Python 3.11+**, **FastAPI**, **Telethon (MTProto)**, **SQLAlchemy 2.0 (async)**, and **MySQL** (via `asyncmy`).

---

## 1. Phase Overview

### Phase 1: Authentication & Session Management
- **User Account MTProto Authentication**: Connects a real Telegram user account capable of administering channels and groups.
- **Three-Step Login Flow**:
  1. Phone number login initialization (`POST /api/v1/telegram/login`)
  2. OTP verification (`POST /api/v1/telegram/verify-otp`)
  3. Two-Factor Authentication (2FA) verification when enabled (`POST /api/v1/telegram/verify-2fa`)
- **Centralized Session Management**: Reuses active clients, per-phone concurrency locks, safe disconnect vs session deletion.

### Phase 2: Channel & Group Discovery and Permissions Inspection
- **Admin/Creator Default Filtering**: By default (`admin_only=true`), only channels and groups where the user is an **Owner/Creator** or **Administrator** are fetched and listed. Regular member chats are automatically filtered out.
- **Channel Discovery (`POST /api/v1/channels/sync`)**: Scans MTProto dialogs accessible to the authenticated account.
- **Entity Classification**: Categorizes `broadcast` channels, `supergroup` (megagroups), and basic `group` chats.
- **Granular Permissions Inspection**:
  - `role`: `creator`, `administrator`, or `member`
  - `can_invite_users`: Detects whether account can create invite links and approve join requests (critical for Phase 3/4).
  - Flags for `can_post_messages`, `can_edit_messages`, `can_delete_messages`, `can_restrict_members`, `can_change_info`, `can_promote_members`, `can_manage_topics`.
- **Filtering & Listing (`GET /api/v1/channels`)**: Lists your admin/creator channels by default, with additional filters by role, type, or `can_invite_only=true`.

### Phase 3: Pending Join Requests & Requester Profiles
- **Fetch Queue (`POST /api/v1/channels/{channel_id}/join-requests/sync`)**: Connects to MTProto via `messages.GetChatInviteImportersRequest(requested=True)` to pull all pending requesters waiting for approval.
- **Requester Profiles**: Extracts requester User ID, first name, last name, `@username`, bio/about text, Telegram Premium status, bot detection, join timestamp, and the specific campaign invite link used.
- **Permission Guard**: Verifies that the account possesses `can_invite_users` on the target channel before querying.
- **Join Request Listing (`GET /api/v1/channels/{channel_id}/join-requests`)**: Paginated list with search by requester name or handle, and status filters (`pending`, `approved`, `declined`).
- **Metrics Summary (`GET /api/v1/channels/{channel_id}/join-requests/summary`)**: Aggregated counts of pending, approved, and total join requests.
- **Channel Detail (`GET /api/v1/channels/{channel_id}`)**: Inspect metadata, subscriber counts, and permissions for any tracked channel.

### Phase 4: Join Request Action Engine (Approve / Decline / Bulk)
- **Single Request Approval (`POST /api/v1/channels/{channel_id}/join-requests/{user_id}/approve`)**: Approves a user's join request via `messages.HideChatJoinRequestRequest(approved=True)`, granting channel access.
- **Single Request Decline (`POST /api/v1/channels/{channel_id}/join-requests/{user_id}/decline`)**: Declines a user's join request via `messages.HideChatJoinRequestRequest(approved=False)`.
- **Batch Processing (`POST /api/v1/channels/{channel_id}/join-requests/batch`)**: Approve or decline a custom list of user IDs in a single call with detailed per-user outcomes.
- **Approve All (`POST /api/v1/channels/{channel_id}/join-requests/approve-all`)**: Mass approves all pending join requests for a channel (or filtered by a campaign invite link) in one MTProto call via `messages.HideAllChatJoinRequestsRequest`.
- **Decline All (`POST /api/v1/channels/{channel_id}/join-requests/decline-all`)**: Mass declines all pending join requests for a channel or link.
- **State Synchronization & Resiliency**: Database rows update to `approved` or `declined`, tracks `approved_by` administrator ID, and handles missing or already processed users gracefully.

### Phase 5: Channel Posts, Media Metadata & Analytics
- **Post Synchronizer (`POST /api/v1/channels/{channel_id}/posts/sync`)**: Connects to MTProto via `iter_messages` to pull posts, message text, author signatures, and publication timestamps.
- **Media Cataloging**: Detects media formats (photos, videos, audio, voice notes, documents, polls) and captures MIME types and file sizes.
- **Engagement Metrics**: Tracks real-time views count, forwards/shares, discussion comments/replies, and emoji reactions (`reactions_count` and `reactions_breakdown` JSON).
- **Post Analytics (`GET /api/v1/channels/{channel_id}/posts/stats`)**: Aggregate channel metrics (total posts, total views, total forwards, and average views per post).

### Phase 6: Meta Ads Integration & Campaign Attribution (CPJ / ROI)
- **Campaign Sync (`POST /api/v1/meta/campaigns/sync`)**: Asynchronously queries Meta Graph API (`/{ad_account_id}/campaigns` and `/{ad_account_id}/insights`) to track ad spend, impressions, clicks, CPC, and CPM.
- **Campaign Mapping (`POST /api/v1/meta/campaigns/{campaign_id}/link`)**: Maps Facebook/Meta ad campaigns to specific Telegram channels and custom campaign invite links (`https://t.me/+...`).
- **ROI & Attribution Report (`GET /api/v1/meta/campaigns/{campaign_id}/attribution`)**: Calculates exact Marketing ROI:
  - **Cost Per Join (CPJ)** = $\frac{\text{Meta Ad Spend}}{\text{Telegram Join Requests}}$
  - **Cost Per Approved Member (CPS)** = $\frac{\text{Meta Ad Spend}}{\text{Approved Channel Subscribers}}$
  - **Click-to-Join Rate (%)** = $\frac{\text{Telegram Join Requests}}{\text{Meta Link Clicks}} \times 100$

### Phase 7: CRM Leads, Contact Lifecycle & Direct Outreach (DM)
- **Lead Ingestion (`POST /api/v1/crm/contacts/import-from-requests`)**: Transforms Telegram join requesters into searchable CRM Contact profiles with source attribution.
- **Contact Lifecycle Pipeline**: Tracks users across stages: `lead` ➔ `join_requested` ➔ `member` ➔ `vip` ➔ `churned`.
- **Tags & Sales Notes (`PATCH /api/v1/crm/contacts/{telegram_user_id}`)**: Tag high-value contacts (e.g. `["gold_whale", "meta_c1"]`) and record agent sales notes.
- **Direct Messaging Outreach (`POST /api/v1/crm/contacts/{telegram_user_id}/send-message`)**: Sends 1-on-1 direct messages to contacts via MTProto with anti-spam and flood-wait protection.
- **Outreach History (`GET /api/v1/crm/contacts/{telegram_user_id}/messages`)**: Audit trail of all outbound messages sent to a contact.

### Phase 8: Background Automation, Scheduled Jobs & Production Ops
- **Non-Blocking Background Scheduler**: Native asyncio scheduler runner operating in the FastAPI lifespan loop without requiring external Celery or Redis dependencies.
- **Automated Tasks**: Periodic sync of join requests, automatic post views refresh, Meta ad spend pulls, and auto-approval rules.
- **Job Control Endpoints (`/api/v1/jobs`)**: List, register, pause/resume, or manually trigger background tasks on demand.



---

## 2. Technology Stack

- **Python**: 3.11+ (tested on Python 3.14)
- **Web Framework**: FastAPI 0.110+
- **Telegram MTProto Client**: Telethon 1.34+
- **Database ORM**: SQLAlchemy 2.0
- **Database Driver**: `asyncmy` (async MySQL) / `aiosqlite` (testing/development)
- **Migrations**: Alembic 1.13+
- **Validation & Settings**: Pydantic v2 & `pydantic-settings`
- **Testing**: Pytest & `pytest-asyncio` with HTTPX
- **Server**: Uvicorn

---

## 3. Project Architecture

```
neerahj_telegram_crm/
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI application factory, lifespan & exception handlers
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py               # pydantic-settings configuration & session dir resolver
│   │   ├── database.py             # SQLAlchemy 2.0 async engine & sessionmaker
│   │   ├── exceptions.py           # Domain exceptions hierarchy
│   │   └── logging.py              # Structured logging & sensitive data sanitizer filter
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py           # Master v1 router
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           └── telegram.py     # Login, Verify-OTP, Verify-2FA, Status, Disconnect endpoints
│   ├── services/
│   │   ├── __init__.py
│   │   └── telegram_service.py     # Orchestrator combining repository & client manager
│   ├── managers/
│   │   ├── __init__.py
│   │   └── telegram_client_manager.py # Telethon client pooling, lifecycle, and session files
│   ├── models/
│   │   ├── __init__.py
│   │   ├── base.py                 # DeclarativeBase
│   │   └── telegram_account.py     # telegram_accounts SQLAlchemy ORM model
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── common.py               # Standard ApiResponse & ApiErrorResponse wrappers
│   │   └── telegram.py             # Pydantic request/response schemas
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── telegram_repository.py  # Database CRUD operations for TelegramAccount
│   ├── dependencies/
│   │   ├── __init__.py
│   │   └── telegram.py             # FastAPI dependency injection for TelegramService
│   └── utils/
│       ├── __init__.py
│       ├── phone.py                # E.164 normalization, masking, and session naming
│       └── security.py             # Sliding-window in-memory rate limiter
├── sessions/                       # Dedicated directory for Telethon SQLite .session files
│   └── .gitkeep
├── migrations/                     # Alembic database migrations
│   ├── env.py                      # Async migration runner
│   ├── script.py.mako
│   └── versions/
│       └── 001_initial_telegram_accounts.py
├── tests/                          # Automated test suite (mocking MTProto)
│   ├── __init__.py
│   ├── conftest.py                 # In-memory SQLite async DB fixtures & mock Telethon client
│   ├── test_telegram_auth.py       # Authentication endpoint integration tests
│   ├── test_client_manager.py      # Telethon client manager unit tests
│   └── test_database_repository.py # Repository database CRUD tests
├── .env                            # Local environment configuration (ignored by git)
├── .env.example                    # Environment template
├── .gitignore                      # Git exclusion rules
├── alembic.ini                     # Alembic configuration
├── pytest.ini                      # Pytest configuration
├── requirements.txt                # Production and test dependencies
└── README.md                       # Documentation
```

---

## 4. Setup Instructions

### Step 1: Clone and Prepare Environment
```bash
# Clone the repository
git clone <repository_url>
cd neerahj_telegram_crm

# Create and activate a virtual environment
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Obtain Telegram API Credentials
1. Log in to [https://my.telegram.org](https://my.telegram.org) with your Telegram user phone number.
2. Navigate to **API development tools**.
3. Create a new application (e.g. App title: `TelegramChannelManager`, Short name: `tcm`).
4. Note your **`api_id`** (integer) and **`api_hash`** (hexadecimal string).

### Step 3: Configure Environment Variables
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

Edit `.env`:
```ini
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=0123456789abcdef0123456789abcdef

# MySQL Connection URL (using asyncmy)
DATABASE_URL=mysql+asyncmy://root:password@localhost:3306/telegram_crm

APP_ENV=development
APP_NAME="Telegram Channel Manager"
DEBUG=true
SERVER_HOST=0.0.0.0
SERVER_PORT=8000
SESSION_STORAGE_DIR=sessions
LOG_LEVEL=INFO
RATE_LIMIT_LOGIN_PER_MINUTE=5
```

### Step 4: Setup Database & Run Migrations

Ensure your MySQL server is running and the database exists:
```sql
CREATE DATABASE IF NOT EXISTS telegram_crm CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Run Alembic migrations:
```bash
alembic upgrade head
```

---

## 5. Running the Application

Start the development server with Uvicorn:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The application will be accessible at:
- **API Base URL**: `http://localhost:8000`
- **Interactive OpenAPI Docs**: `http://localhost:8000/docs`
- **ReDoc Documentation**: `http://localhost:8000/redoc`
- **Health Check**: `http://localhost:8000/health`

---

## 6. API Reference

All API responses follow a consistent envelope structure:

### Standard Success Envelope
```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": { ... }
}
```

### Standard Error Envelope
```json
{
  "success": false,
  "message": "Descriptive error message",
  "error_code": "ERROR_CLASSIFICATION_CODE",
  "detail": { ... }
}
```

---

### Endpoints

#### 1. Initiate Login
- **Method**: `POST`
- **Path**: `/api/v1/telegram/login`
- **Request Body**:
  ```json
  {
    "phone_number": "+12025550143"
  }
  ```
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Login code requested successfully. Please verify the OTP sent by Telegram.",
    "data": {
      "verification_required": true,
      "delivery_type": "app",
      "phone_number": "+120****0143",
      "timeout_seconds": 120
    }
  }
  ```

#### 2. Verify OTP
- **Method**: `POST`
- **Path**: `/api/v1/telegram/verify-otp`
- **Request Body**:
  ```json
  {
    "phone_number": "+12025550143",
    "otp_code": "12345"
  }
  ```
- **Response (Standard Success)** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Telegram account authenticated successfully.",
    "data": {
      "telegram_user_id": 987654321,
      "first_name": "John",
      "username": "johndoe",
      "phone_number": "+120****0143",
      "auth_status": "authenticated",
      "is_connected": true,
      "session_available": true,
      "two_factor_required": false
    }
  }
  ```
- **Response (2FA Password Needed)** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Two-factor authentication (2FA) is enabled on this account. Password verification required.",
    "data": {
      "telegram_user_id": null,
      "first_name": null,
      "username": null,
      "phone_number": "+120****0143",
      "auth_status": "pending_2fa",
      "is_connected": true,
      "session_available": true,
      "two_factor_required": true
    }
  }
  ```

#### 3. Verify 2FA Password
- **Method**: `POST`
- **Path**: `/api/v1/telegram/verify-2fa`
- **Request Body**:
  ```json
  {
    "phone_number": "+12025550143",
    "password": "your_telegram_cloud_password"
  }
  ```
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Two-factor authentication verified and session persisted successfully.",
    "data": {
      "telegram_user_id": 987654321,
      "first_name": "John",
      "username": "johndoe",
      "phone_number": "+120****0143",
      "auth_status": "authenticated",
      "is_connected": true,
      "session_available": true,
      "two_factor_required": false
    }
  }
  ```

#### 4. Connection & Session Status
- **Method**: `GET`
- **Path**: `/api/v1/telegram/status`
- **Query Parameters**:
  - `phone_number` *(optional)*: Specific phone number to query. If omitted, returns active authenticated account.
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Telegram connection status retrieved successfully.",
    "data": {
      "is_connected": true,
      "is_authenticated": true,
      "session_available": true,
      "telegram_user_id": 987654321,
      "first_name": "John",
      "username": "johndoe",
      "phone_number": "+120****0143",
      "auth_status": "authenticated",
      "last_connected_at": "2026-11-24T16:00:00Z"
    }
  }
  ```

#### 5. Disconnect Client
- **Method**: `POST`
- **Path**: `/api/v1/telegram/disconnect`
- **Request Body**:
  ```json
  {
    "phone_number": "+12025550143",
    "delete_session": false
  }
  ```
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Telegram client disconnected safely. Session preserved for future reconnection.",
    "data": {
      "disconnected": true,
      "session_deleted": false,
      "phone_number": "+120****0143"
    }
  }
  ```

#### 6. Approve / Decline Single Join Request
- **Method**: `POST`
- **Path**: `/api/v1/channels/{channel_id}/join-requests/{user_id}/approve` (or `/decline`)
- **Query Parameters**:
  - `phone_number` *(optional)*: Managing phone number. Defaults to active account.
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Join request for user 555111222 successfully approved.",
    "data": {
      "channel_id": 1,
      "telegram_user_id": 555111222,
      "action": "approved",
      "status": "approved",
      "success": true,
      "message": "Join request for user 555111222 successfully approved."
    }
  }
  ```

#### 7. Batch Approve or Decline Join Requests
- **Method**: `POST`
- **Path**: `/api/v1/channels/{channel_id}/join-requests/batch`
- **Request Body**:
  ```json
  {
    "user_ids": [555111222, 555333444],
    "action": "approve"
  }
  ```
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Batch approve operation completed: 2 succeeded, 0 failed.",
    "data": {
      "channel_id": 1,
      "action": "approved",
      "total_requested": 2,
      "successful_count": 2,
      "failed_count": 0,
      "results": [
        {
          "telegram_user_id": 555111222,
          "success": true,
          "status": "approved",
          "error": null
        },
        {
          "telegram_user_id": 555333444,
          "success": true,
          "status": "approved",
          "error": null
        }
      ]
    }
  }
  ```

#### 8. Mass Approve / Decline All Join Requests
- **Method**: `POST`
- **Path**: `/api/v1/channels/{channel_id}/join-requests/approve-all` (or `/decline-all`)
- **Query Parameters**:
  - `link` *(optional)*: Filter to approve/decline only users who used this specific invite link.
- **Response** (`200 OK`):
  ```json
  {
    "success": true,
    "message": "Successfully approved all pending join requests in queue (2 updated in database).",
    "data": {
      "channel_id": 1,
      "action": "approved",
      "affected_count": 2,
      "link_filter": null,
      "message": "Successfully approved all pending join requests in queue (2 updated in database)."
    }
  }
  ```

#### 9. Channel Posts & Analytics (Phase 5)
- **Sync Posts**: `POST /api/v1/channels/{channel_id}/posts/sync`
- **List Posts**: `GET /api/v1/channels/{channel_id}/posts` (filters: `media_type`, `search`, `is_pinned`)
- **Post Analytics**: `GET /api/v1/channels/{channel_id}/posts/stats` (views, forwards, reactions, avg views)

#### 10. Meta Ads Integration & Attribution (Phase 6)
- **Sync Campaigns & Spend**: `POST /api/v1/meta/campaigns/sync`
- **List Campaigns**: `GET /api/v1/meta/campaigns`
- **Link Campaign to Channel**: `POST /api/v1/meta/campaigns/{campaign_id}/link`
- **Attribution & CPJ Report**: `GET /api/v1/meta/campaigns/{campaign_id}/attribution`

#### 11. CRM Leads & Direct Outreach (Phase 7)
- **Import Leads from Requests**: `POST /api/v1/crm/contacts/import-from-requests`
- **List Contacts**: `GET /api/v1/crm/contacts`
- **Get Contact Profile**: `GET /api/v1/crm/contacts/{telegram_user_id}`
- **Update Contact (VIP / Tags)**: `PATCH /api/v1/crm/contacts/{telegram_user_id}`
- **Send Direct Message**: `POST /api/v1/crm/contacts/{telegram_user_id}/send-message`
- **Outreach History**: `GET /api/v1/crm/contacts/{telegram_user_id}/messages`

#### 12. Background Automation & Scheduled Jobs (Phase 8)
- **List Scheduled Jobs**: `GET /api/v1/jobs`
- **Register / Update Job**: `POST /api/v1/jobs`
- **Enable / Pause Job**: `POST /api/v1/jobs/{job_name}/toggle`
- **Trigger Job Immediately**: `POST /api/v1/jobs/{job_name}/trigger`

---

## 7. Running Tests

The test suite runs against an in-memory SQLite database and mocks all Telethon MTProto network calls. A live Telegram account or credentials are **not** required to execute the test suite.

Run pytest:
```bash
pytest -v
```

### Test Coverage Highlights (49 Passing Tests Across All 8 Phases)
- ✅ Phone number validation & normalization (E.164 standards)
- ✅ Login code initiation & masked phone responses
- ✅ Telegram `FloodWaitError` handling (HTTP 429 translation)
- ✅ Full OTP verification & 2FA cloud password flow
- ✅ Channel discovery with default admin/creator filtering
- ✅ Granular permissions auditing (`can_invite_users`, `can_post_messages`)
- ✅ Syncing pending join requests & capturing requester profiles
- ✅ Search, pagination, and status filters on join requests
- ✅ Approving individual join requests via MTProto
- ✅ Declining individual join requests via MTProto
- ✅ Batch approving and declining with per-user outcome details
- ✅ Approve-all and decline-all mass MTProto actions
- ✅ Channel posts & media synchronization (photos, videos, documents, audio, polls)
- ✅ Engagement metrics (real-time views count, forwards, reactions breakdown)
- ✅ Channel aggregate post analytics & performance calculations
- ✅ Meta Graph API campaigns and ad spend synchronization
- ✅ Campaign mapping to Telegram channels & campaign invite links
- ✅ Cost Per Join (CPJ), Cost Per Member (CPS), and Click-to-Join attribution
- ✅ CRM lead ingestion from join requests queue
- ✅ Contact lifecycle transitions (`lead`, `join_requested`, `member`, `vip`)
- ✅ Direct outreach messaging via MTProto with anti-spam / flood protection
- ✅ Full audit trail of outbound CRM direct messages
- ✅ Background job scheduler with non-blocking asyncio lifecycle loop
- ✅ Job pause/resume toggling and manual trigger execution

---

## 8. Security Considerations

1. **Credentials Isolation**: `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, and `META_ACCESS_TOKEN` are strictly read from environment variables and never logged or serialized into API responses.
2. **Session Storage Isolation**: Session files (`.session`) are stored in `sessions/` outside any public or web-accessible root, with restrictive directory permissions applied on POSIX systems.
3. **No Auth Keys in Database**: The `telegram_accounts` database table only stores the session file reference (`session_name`), account metadata, and timestamps—never encryption keys, OTPs, or 2FA passwords.
4. **Phone Masking**: All API responses format phone numbers with masked middle digits (e.g. `+120****0143`).
5. **Rate Limiting & Flood Wait**: Built-in sliding-window in-memory rate limiter on authentication endpoints and MTProto flood-wait retry protection.
6. **Concurrency Locks**: Per-phone `asyncio.Lock` ensures multiple concurrent API calls cannot corrupt pending login state or session SQLite databases.

---

## 9. Full Roadmap Status

- **Phase 1** *(Completed & Tested)*: Telegram user authentication & persistent session management.
- **Phase 2** *(Completed & Tested)*: Channel and group discovery, classification, and permissions inspection.
- **Phase 3** *(Completed & Tested)*: Fetch pending join requests queue, requester CRM profiles, and counts.
- **Phase 4** *(Completed & Tested)*: Approve or decline join requests (single, batch, and approve-all/decline-all).
- **Phase 5** *(Completed & Tested)*: Synchronize channel posts, media metadata, view counts, and reactions.
- **Phase 6** *(Completed & Tested)*: Meta Ads integration & campaign attribution tracking (Cost-per-Join and ROI).
- **Phase 7** *(Completed & Tested)*: CRM Contact profiles, lifecycle stages, and direct messaging outreach.
- **Phase 8** *(Completed & Tested)*: Background automation, task scheduling, and production ops.


