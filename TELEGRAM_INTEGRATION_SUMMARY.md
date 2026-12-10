# Telegram Integration Summary

## What We Have Built

### 1. Append-Only Membership Event Log (`telegram_member_events`)
- **Model:** `app/models/telegram_member_event.py`
- **Tracked Events:** `approved`, `joined`, `rejoined`, `left`, `removed`, `banned`
- **Stored Fields:** `channel_id`, `telegram_chat_id`, `telegram_user_id`, `event_type`, `event_timestamp` (UTC), `admin_id`, `source` (`bot_api_webhook`, `bot_api_polling`, `telethon_mtproto`), and unique `idempotency_key`.
- **Key Guarantees:**
  - `approved` and `joined` are tracked as distinct events (approval never assumes join).
  - Subsequent joins after a prior leave/removal are recorded as `rejoined`, preserving all previous history.
  - Duplicate updates are skipped idempotently.

### 2. Daily Broadcast Stats & 93-Day Trends (`telegram_channel_daily_stats`)
- **Model:** `app/models/telegram_channel_daily_stat.py`
- **Stored Metrics:** `date_utc`, `joined_count`, `left_count`, `total_followers`, `views_per_post`, `shares_per_post`, `notifications_enabled_pct`.
- **Sync:** `sync_live_metrics_from_telegram` in `app/services/analytics_service.py` fetches `GetBroadcastStatsRequest` (93-day daily trends) and the latest 200 members (`GetParticipantsRequest`), upserting daily stats and backfilling `joined` timestamps.

### 3. Bot API Webhook & Telethon MTProto Coexistence
- **Bot API Webhook:** `POST /api/v1/telegram/bot/webhook` (`app/api/v1/endpoints/telegram.py`) processes `chat_member` and `chat_join_request` updates via `MemberEventService` (`app/services/member_event_service.py`).
- **Telethon Hooks:** `JoinRequestService` (`app/services/join_request_service.py`) emits `approved` events on single/batch approvals; `AnalyticsService` emits `left` / `removed` / `banned` events from Telegram's Admin Log.

### 4. API Endpoints
- `GET /api/v1/analytics/member-events/summary` — Channel-wise & date-wise event counts.
- `GET /api/v1/analytics/member-events` — Paginated membership event history log.
- `GET /api/v1/analytics/trends` — Daily `joined`, `left`, and `total_followers` trends.
- `GET /api/v1/join-requests` — Enriched with `processed_at`, `approved_by`, `latest_member_event`, `latest_member_event_at`, and `member_event_admin_id`.

### 5. Frontend Views
- **Dashboard (`DashboardView.tsx` & `MemberEventsSection.tsx`):** Shows **counts and daily trends only** (event counts + 14-day Broadcast Daily Trend table), auto-refreshing after **Sync Live Retention**.
- **Join Requests (`RequestsView.tsx`):** Shows `Approved` / `Declined` timestamps (`processed_at`) and latest membership events per user.

---

## Known Telegram API Limitations
- **Bot API Historical Backfill:** Bot API only delivers `chat_member` / `chat_join_request` updates after the bot is added as an admin with `can_invite_users` and `can_restrict_members` and `allowed_updates=["chat_member", "chat_join_request"]`.
- **MTProto Admin Log:** `GetAdminLog` retains only the last ~48 hours of leave/kick/ban events.
- **Invite Link Stats:** `GetAdminsWithInvitesRequest` requires creator/invite-link admin privileges on the channel.
