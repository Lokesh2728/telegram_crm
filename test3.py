# """
# Telegram single-channel report (Telethon, user account that is ADMIN of the channel).

# Usage (PowerShell):
#     python channel_report.py                          # default channel, yesterday
#     python channel_report.py -1002410494322           # one channel, yesterday
#     python channel_report.py -1002410494322 0         # today
#     python channel_report.py -1002410494322 2         # day before yesterday
#     python channel_report.py "@channelname" 1         # QUOTE the @ in PowerShell
#     python channel_report.py mychannels               # list channels this account can see

# Save output too:
#     python channel_report.py -1002410494322 | Tee-Object report.txt

# .env needs:  TELEGRAM_API_ID=...   TELEGRAM_API_HASH=...
# """
# import os, sys, json, asyncio
# from datetime import datetime, timedelta, timezone

# from dotenv import load_dotenv
# from telethon import TelegramClient, errors
# from telethon.tl import functions, types

# load_dotenv()
# API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
# API_HASH = os.getenv("TELEGRAM_API_HASH", "")
# SESSION = "analytics_session"
# DEFAULT_CHANNEL = -1002410494322   # GOLD AUTOBOT

# IST = timezone(timedelta(hours=5, minutes=30))
# client = TelegramClient(SESSION, API_ID, API_HASH)


# # =====================================================================
# # Generic helpers
# # =====================================================================
# def cut(v, n=48):
#     s = "-" if v is None or v == "" else str(v)
#     return s if len(s) <= n else s[:n - 3] + "..."


# def dt_ist(dt):
#     return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S") if dt else "-"


# def tm_ist(dt):
#     return dt.astimezone(IST).strftime("%H:%M:%S") if dt else "-"


# def utc_str(dt):
#     return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC") if dt else "-"


# def day_range(days_ago=1):
#     """Start/end of a calendar day in IST. 0 = today, 1 = yesterday."""
#     start = (datetime.now(IST) - timedelta(days=days_ago)).replace(
#         hour=0, minute=0, second=0, microsecond=0)
#     return start, start + timedelta(days=1)


# def table(title, headers, rows):
#     rows = [[cut(c) for c in r] for r in rows]
#     print(f"\n### {title}  [{len(rows)} rows]")
#     if not rows:
#         print("(none)")
#         return
#     widths = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
#     sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
#     print(sep)
#     print("| " + " | ".join(h.ljust(w) for h, w in zip(headers, widths)) + " |")
#     print(sep)
#     for r in rows:
#         print("| " + " | ".join(c.ljust(w) for c, w in zip(r, widths)) + " |")
#     print(sep)


# async def safe(title, coro):
#     """Run one report section; a failure prints a line and the report continues."""
#     try:
#         await coro
#     except errors.FloodWaitError as e:
#         print(f"\n### {title}\n!! flood wait: Telegram asks to wait {e.seconds}s, run again later")
#     except Exception as e:
#         print(f"\n### {title}\n!! failed: {type(e).__name__}: {e}")


# def full_name(u):
#     return f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()


# NAMES = {}


# async def name_of(uid):
#     if not uid:
#         return "-"
#     if uid not in NAMES:
#         try:
#             u = await client.get_entity(uid)
#             NAMES[uid] = f"@{u.username}" if getattr(u, "username", None) else (full_name(u) or str(uid))
#         except Exception:
#             NAMES[uid] = str(uid)
#     return NAMES[uid]


# def uname_from(users, uid):
#     u = users.get(uid)
#     if not u:
#         return str(uid)
#     return f"@{u.username}" if u.username else (full_name(u) or str(uid))


# # =====================================================================
# # Telegram data helpers
# # =====================================================================
# async def importers_for(ent, link=None, requested=None):
#     """Users who joined / requested (optionally per invite link). requested=True -> pending only."""
#     rows, users = [], {}
#     offset_date, offset_user = None, types.InputUserEmpty()
#     while True:
#         res = await client(functions.messages.GetChatInviteImportersRequest(
#             peer=ent, link=link, requested=requested,
#             offset_date=offset_date, offset_user=offset_user, limit=100))
#         users.update({u.id: u for u in res.users})
#         if not res.importers:
#             break
#         rows.extend(res.importers)
#         last = res.importers[-1]
#         offset_date = last.date
#         offset_user = await client.get_input_entity(last.user_id)
#         if len(res.importers) < 100:
#             break
#     return rows, users


# async def all_links(ent):
#     out = []
#     admins = await client(functions.messages.GetAdminsWithInvitesRequest(peer=ent))
#     for a in admins.admins:
#         res = await client(functions.messages.GetExportedChatInvitesRequest(
#             peer=ent, admin_id=await client.get_input_entity(a.admin_id), limit=100))
#         out.extend(res.invites)
#     return out


# async def get_stats(ent):
#     """Returns (stats, sender_or_None). Caller must disconnect sender."""
#     req = functions.stats.GetBroadcastStatsRequest(channel=ent, dark=False)
#     sender = None
#     try:
#         res = await client(req)
#     except errors.StatsMigrateError as e:
#         sender = await client._borrow_exported_sender(e.dc)
#         res = await sender.send(req)
#     return res, sender


# async def load_graph(graph, sender=None):
#     if isinstance(graph, types.StatsGraphAsync):
#         req = functions.stats.LoadAsyncGraphRequest(token=graph.token)
#         graph = await (sender.send(req) if sender else client(req))
#     if isinstance(graph, types.StatsGraph):
#         return json.loads(graph.json.data)
#     return None


# def graph_columns(data):
#     cols = {c[0]: c[1:] for c in data["columns"]}
#     keys = [k for k in cols if k != "x"]
#     labels = [data.get("names", {}).get(k, k) for k in keys]
#     return cols, keys, labels


# async def graph_table(title, g, sender, mode="daily", last_n=None):
#     data = await load_graph(g, sender)
#     if not data:
#         print(f"\n### {title}\n(no data)")
#         return
#     cols, keys, labels = graph_columns(data)
#     if mode == "daily" and len(cols.get("x", [])) > 1:
#         rows = []
#         for i, x in enumerate(cols["x"]):
#             d = datetime.fromtimestamp(x / 1000, timezone.utc).strftime("%Y-%m-%d")
#             rows.append([d] + [cols[k][i] for k in keys])
#         rows.reverse()  # newest first
#         if last_n:
#             rows = rows[:last_n]
#         table(title, ["Date (UTC)"] + labels, rows)
#     else:
#         rows = [[lbl, sum(v or 0 for v in cols[k])] for k, lbl in zip(keys, labels)]
#         rows.sort(key=lambda r: -r[1])
#         table(title, ["Name", "Total"], rows)


# # =====================================================================
# # Admin log helpers (Telegram keeps only ~48 hours)
# # =====================================================================
# EVENT_LABEL = {
#     "ParticipantJoin": "Joined",
#     "ParticipantLeave": "Left",
#     "ParticipantJoinByInvite": "Joined via link",
#     "ParticipantJoinByRequest": "Approved request",
#     "ParticipantInvite": "Added by admin",
#     "ParticipantToggleBan": "Ban/restrict change",
#     "ParticipantToggleAdmin": "Admin change",
# }


# def event_label(a):
#     kind = type(a).__name__.replace("ChannelAdminLogEventAction", "")
#     if kind == "ParticipantToggleBan":
#         np_ = getattr(a, "new_participant", None)
#         rights = getattr(np_, "banned_rights", None)
#         if isinstance(np_, types.ChannelParticipantBanned) and rights and rights.view_messages:
#             return "Banned"
#         return "Unbanned/restriction changed"
#     return EVENT_LABEL.get(kind, kind)


# def target_id(a):
#     p = getattr(a, "new_participant", None) or getattr(a, "participant", None)
#     if p is None:
#         return None
#     uid = getattr(p, "user_id", None)
#     if uid:
#         return uid
#     return getattr(getattr(p, "peer", None), "user_id", None)


# async def fetch_log(ent, start=None, end=None, limit=2000):
#     """Admin-log events newest-first, optionally limited to [start, end)."""
#     events = []
#     # Telethon naming: restrict/unrestrict = Telegram's ban/unban filter, ban/unban = kick/unkick
#     async for ev in client.iter_admin_log(
#             ent, limit=limit,
#             join=True, leave=True, invite=True,
#             restrict=True, unrestrict=True, ban=True, unban=True):
#         if start and ev.date < start:
#             break
#         if end and ev.date >= end:
#             continue
#         events.append(ev)
#     return events


# async def event_row(ev):
#     a = ev.original.action
#     label = event_label(a)
#     tid = target_id(a)
#     if tid:      # admin acted on someone (invite / ban / approve)
#         user, by = await name_of(tid), await name_of(ev.user_id)
#     else:        # user did it themselves (join / leave)
#         user, by = await name_of(ev.user_id), "-"
#     appr = await name_of(a.approved_by) if getattr(a, "approved_by", None) else "-"
#     inv = getattr(a, "invite", None)
#     link = (inv.title or inv.link) if inv is not None and getattr(inv, "link", None) else "-"
#     return label, user, by, appr, link


# # =====================================================================
# # PART A - FULL CHANNEL REPORT
# # =====================================================================
# async def report_full(ent):
#     print("\n" + "#" * 70 + "\n# PART A - FULL CHANNEL REPORT\n" + "#" * 70)

#     async def s_info():
#         fc = (await client(functions.channels.GetFullChannelRequest(ent))).full_chat
#         table("A1. CHANNEL INFO", ["Field", "Value"], [
#             ["Title", ent.title], ["ID", ent.id], ["Username", ent.username],
#             ["Members", fc.participants_count], ["Admins", fc.admins_count],
#             ["Kicked", fc.kicked_count], ["Banned", fc.banned_count],
#             ["Pending requests", fc.requests_pending],
#             ["Can view stats", fc.can_view_stats],
#             ["Report time (IST)", dt_ist(datetime.now(IST))],
#         ])

#     async def s_admins():
#         rows = []
#         async for p in client.iter_participants(ent, filter=types.ChannelParticipantsAdmins()):
#             part = getattr(p, "participant", None)
#             role = "creator" if isinstance(part, types.ChannelParticipantCreator) else "admin"
#             rows.append([p.id, p.username, full_name(p), role])
#         table("A2. ADMINS", ["ID", "Username", "Name", "Role"], rows)
#         rows = []
#         async for p in client.iter_participants(ent, filter=types.ChannelParticipantsKicked()):
#             rows.append([p.id, p.username, full_name(p)])
#         table("A3. BANNED / KICKED", ["ID", "Username", "Name"], rows)

#     async def s_links():
#         rows = []
#         for inv in await all_links(ent):
#             rows.append([inv.title, inv.link, await name_of(inv.admin_id), inv.usage,
#                          inv.requested, inv.request_needed, inv.revoked, dt_ist(inv.date)])
#         table("A4. INVITE LINKS", ["Title", "Link", "Admin", "Joined", "Pending",
#                                    "Needs approval", "Revoked", "Created (IST)"], rows)

#     async def s_pending():
#         rws, users = await importers_for(ent, requested=True)
#         rws.sort(key=lambda r: r.date, reverse=True)
#         table("A5. ALL PENDING JOIN REQUESTS",
#               ["Requested (IST)", "User", "User ID", "About"],
#               [[dt_ist(r.date), uname_from(users, r.user_id), r.user_id, r.about] for r in rws])

#     async def s_joined_per_link():
#         rows = []
#         for inv in await all_links(ent):
#             rws, users = await importers_for(ent, link=inv.link)
#             for r in rws:
#                 ap = await name_of(r.approved_by) if r.approved_by else "-"
#                 rows.append([dt_ist(r.date), inv.title or inv.link, uname_from(users, r.user_id),
#                              r.user_id, r.requested, ap])
#         rows.sort(key=lambda r: r[0], reverse=True)
#         table("A6. JOINED / APPROVED PER LINK (all time)",
#               ["Time (IST)", "Link", "User", "User ID", "Via request", "Approved by"], rows)

#     async def s_adminlog():
#         events = await fetch_log(ent)
#         rows, summary = [], {}
#         for ev in events:
#             label, user, by, appr, link = await event_row(ev)
#             rows.append([dt_ist(ev.date), label, user, by, appr, link])
#             day = ev.date.astimezone(IST).strftime("%Y-%m-%d")
#             summary.setdefault(day, {})
#             summary[day][label] = summary[day].get(label, 0) + 1
#         labels = sorted({l for d in summary.values() for l in d})
#         srows = [[d] + [summary[d].get(l, 0) for l in labels] for d in sorted(summary, reverse=True)]
#         table("A7. DAY-WISE EVENT COUNTS (admin log, last ~48h, IST)", ["Date"] + labels, srows)
#         table("A8. ALL EVENTS (admin log, newest first, IST)",
#               ["Time (IST)", "Event", "User", "By", "Approved by", "Link"], rows)

#     async def s_members():
#         rows = []
#         async for p in client.iter_participants(ent, limit=200, filter=types.ChannelParticipantsRecent()):
#             part = getattr(p, "participant", None)
#             rows.append([dt_ist(getattr(part, "date", None)), p.id, p.username, full_name(p),
#                          getattr(part, "inviter_id", None)])
#         table("A9. LATEST 200 MEMBERS (join time, IST)",
#               ["Joined", "ID", "Username", "Name", "Invited by ID"], rows)

#     async def s_stats():
#         res, sender = await get_stats(ent)
#         try:
#             table("A10. BROADCAST STATS OVERVIEW", ["Metric", "Current", "Previous"], [
#                 ["Followers", res.followers.current, res.followers.previous],
#                 ["Views per post", res.views_per_post.current, res.views_per_post.previous],
#                 ["Shares per post", res.shares_per_post.current, res.shares_per_post.previous],
#                 ["Notifications enabled (%)",
#                  round(100 * res.enabled_notifications.part / max(res.enabled_notifications.total, 1), 2), "-"],
#                 ["Period (UTC)", f"{utc_str(res.period.min_date)} -> {utc_str(res.period.max_date)}", "-"],
#             ])
#             await graph_table("A11. DAILY JOINED / LEFT (stats graph)", res.followers_graph, sender)
#             await graph_table("A12. DAILY GROWTH", res.growth_graph, sender)
#             await graph_table("A13. NEW FOLLOWERS BY SOURCE (total)", res.new_followers_by_source_graph, sender, "total")
#             await graph_table("A14. FOLLOWER LANGUAGES", res.languages_graph, sender, "total")
#             await graph_table("A15. VIEWS BY SOURCE (total)", res.views_by_source_graph, sender, "total")
#         finally:
#             if sender:
#                 await sender.disconnect()

#     for title, fn in [("channel info", s_info), ("admins", s_admins), ("links", s_links),
#                       ("pending", s_pending), ("joined per link", s_joined_per_link),
#                       ("admin log", s_adminlog), ("members", s_members), ("stats", s_stats)]:
#         await safe(title, fn())


# # =====================================================================
# # PART B - ONE-DAY REPORT (default: yesterday, IST)
# # =====================================================================
# async def report_day(ent, days_ago=1):
#     start, end = day_range(days_ago)
#     print("\n" + "#" * 70)
#     print(f"# PART B - DAY REPORT for {start:%Y-%m-%d} (IST)  [{start:%H:%M} -> {end:%Y-%m-%d %H:%M}]")
#     print("#" * 70)

#     async def s_events():
#         events = await fetch_log(ent, start=start, end=end)
#         rows, counts = [], {}
#         for ev in reversed(events):   # oldest -> newest
#             label, user, by, appr, link = await event_row(ev)
#             counts[label] = counts.get(label, 0) + 1
#             rows.append([tm_ist(ev.date), label, user, by, appr, link])
#         table("B1. SUMMARY (counts per event type)", ["Event", "Count"],
#               sorted([[k, v] for k, v in counts.items()], key=lambda r: -r[1]))
#         table("B2. ALL EVENTS (oldest -> newest, IST)",
#               ["Time (IST)", "Event", "User", "By", "Approved by", "Link"], rows)
#         for label, title in [("Approved request", "B3. APPROVED REQUESTS"),
#                              ("Left", "B4. USERS WHO LEFT"),
#                              ("Joined", "B5. JOINED DIRECTLY"),
#                              ("Joined via link", "B6. JOINED VIA INVITE LINK"),
#                              ("Banned", "B7. BANNED")]:
#             sub = [[r[0], r[2], r[3], r[4], r[5]] for r in rows if r[1] == label]
#             table(title, ["Time (IST)", "User", "By", "Approved by", "Link"], sub)
#         if not events:
#             print("\nNo admin-log events for this day. Telegram keeps only ~48h of log, "
#                   "so older days can only be seen in the stats graph below.")

#     async def s_requests():
#         rws, users = await importers_for(ent, requested=True)
#         day = sorted([r for r in rws if start <= r.date < end], key=lambda r: r.date)
#         table("B8. REQUESTS MADE THAT DAY (still pending)", ["Time (IST)", "User", "User ID", "About"],
#               [[tm_ist(r.date), uname_from(users, r.user_id), r.user_id, r.about] for r in day])

#     async def s_links():
#         rows = []
#         for inv in await all_links(ent):
#             rws, users = await importers_for(ent, link=inv.link)
#             for r in sorted([x for x in rws if start <= x.date < end], key=lambda x: x.date):
#                 ap = await name_of(r.approved_by) if r.approved_by else "-"
#                 rows.append([tm_ist(r.date), inv.title or inv.link, uname_from(users, r.user_id),
#                              r.user_id, r.requested, ap])
#         rows.sort(key=lambda r: r[0])
#         table("B9. JOINED / APPROVED VIA LINKS THAT DAY",
#               ["Time (IST)", "Link", "User", "User ID", "Via request", "Approved by"], rows)

#     async def s_stats():
#         res, sender = await get_stats(ent)
#         try:
#             data = await load_graph(res.followers_graph, sender)
#             if not data:
#                 print("\n### B10. STATS GRAPH\n(no data)")
#                 return
#             cols, keys, labels = graph_columns(data)
#             rows = []
#             for i, x in enumerate(cols["x"]):
#                 d = datetime.fromtimestamp(x / 1000, timezone.utc).date()
#                 mark = "<- report day" if d == start.date() else ""
#                 rows.append([d.strftime("%Y-%m-%d")] + [cols[k][i] for k in keys] + [mark])
#             rows.reverse()
#             table("B10. DAILY JOINED / LEFT (stats graph, last 7 days, UTC dates)",
#                   ["Date (UTC)"] + labels + ["Note"], rows[:7])
#         finally:
#             if sender:
#                 await sender.disconnect()

#     for title, fn in [("events", s_events), ("requests", s_requests),
#                       ("links", s_links), ("stats graph", s_stats)]:
#         await safe(title, fn())


# # =====================================================================
# # list channels
# # =====================================================================
# async def list_channels():
#     rows = []
#     async for d in client.iter_dialogs():
#         e = d.entity
#         if getattr(e, "broadcast", False):
#             role = "admin" if (e.creator or e.admin_rights) else "member"
#             rows.append([d.id, e.username, e.title, role])
#     table("YOUR CHANNELS", ["ID (use this)", "Username", "Title", "Role"], rows)


# # =====================================================================
# # main
# # =====================================================================
# async def main():
#     sys.stdout.reconfigure(encoding="utf-8")
#     arg1 = sys.argv[1] if len(sys.argv) > 1 else None

#     await client.start()   # first run asks phone + code, then saves the session

#     if arg1 == "mychannels":
#         await list_channels()
#         return

#     channel = arg1 if arg1 is not None else DEFAULT_CHANNEL
#     if isinstance(channel, str) and channel.lstrip("-").isdigit():
#         channel = int(channel)
#     days_ago = int(sys.argv[2]) if len(sys.argv) > 2 else 1

#     ent = await client.get_entity(channel)
#     print(f"Channel: {ent.title}  (id {ent.id})")
#     print(f"Run at : {dt_ist(datetime.now(IST))} IST")

#     await report_full(ent)
#     await report_day(ent, days_ago)
#     print("\nDone.")


# if __name__ == "__main__":
#     asyncio.run(main())


import os
import time
import uuid
import hashlib
import requests

from dotenv import load_dotenv

load_dotenv()

DATASET_ID = os.getenv("META_CAPI_DATASET_ID")
ACCESS_TOKEN = os.getenv("META_CAPI_ACCESS_TOKEN")
TEST_EVENT_CODE = os.getenv("META_CAPI_TEST_EVENT_CODE")

API_VERSION = "v25.0"


def hash_value(value):
    return hashlib.sha256(
        value.strip().lower().encode("utf-8")
    ).hexdigest()


def send_test_event():

    print("\n========== META CAPI CONFIGURATION ==========")
    print("Dataset ID:", DATASET_ID)
    print("Test Event Code:", TEST_EVENT_CODE)
    print("API Version:", API_VERSION)
    print("Access Token Loaded:", bool(ACCESS_TOKEN))
    print("=============================================\n")

    if not all([DATASET_ID, ACCESS_TOKEN, TEST_EVENT_CODE]):
        raise ValueError("Missing Meta configuration in .env")

    url = (
        f"https://graph.facebook.com/"
        f"{API_VERSION}/{DATASET_ID}/events"
    )

    event_id = f"capi_debug_{uuid.uuid4().hex}"

    payload = {
        "data": [
            {
                "event_time": int(time.time()),
                "event_name": "Subscribe",
                "event_id": f"subscribe_debug_{uuid.uuid4().hex}",
                "action_source": "website",
                "event_source_url": "https://example.com/test",
                "user_data": {
                    "external_id": [
                        hash_value("test_user_001")
                    ],
                    "client_user_agent": "Mozilla/5.0"
                }
            }
        ],
        "test_event_code": TEST_EVENT_CODE
    }

    print("========== REQUEST DETAILS ==========")
    print("Endpoint:", url)
    print("Dataset ID:", DATASET_ID)
    print("Event Name:", payload["data"][0]["event_name"])
    print("Event ID:", event_id)
    print("Action Source:", payload["data"][0]["action_source"])
    print("Test Event Code:", payload["test_event_code"])
    print("Event Time:", payload["data"][0]["event_time"])
    print("Payload:", payload)
    print("=====================================\n")

    print("Sending test event to Meta...")

    try:
        response = requests.post(
            url,
            params={"access_token": ACCESS_TOKEN},
            json=payload,
            timeout=30
        )

        print("\n========== META RESPONSE ==========")
        print("HTTP Status:", response.status_code)
        print("Response Headers:", dict(response.headers))
        print("Response Body:", response.text)
        print("===================================\n")

        result = response.json()

        if response.ok and result.get("events_received", 0) > 0:
            print("SUCCESS: Meta accepted the event.")
            print("Event ID:", event_id)
        else:
            print("FAILED: Meta did not accept the event.")

    except requests.exceptions.RequestException as error:
        print("REQUEST ERROR:", str(error))

    except ValueError:
        print("Invalid JSON response from Meta.")


if __name__ == "__main__":
    send_test_event()
