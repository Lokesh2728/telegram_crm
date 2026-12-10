import React, { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw, AlertTriangle } from "lucide-react";
import { fetchApi } from "../../lib/api";
import { Skeleton } from "../common/Skeleton";
import type { ChannelItem } from "../../types/api";

interface Props {
  channel: ChannelItem;
  onBack: () => void;
}

const TABS = [
  { id: "overview", label: "A1–A4 Info, Admins, Kicked & Links" },
  { id: "requests", label: "A5–A6 Pending & Link Joins" },
  { id: "adminlog", label: "A7–A8 Admin Log Events" },
  { id: "members", label: "A9 Latest 200 Members" },
  { id: "stats", label: "A10–A15 Broadcast Stats" },
  { id: "day", label: "Part B Day Report" },
] as const;

type TabId = (typeof TABS)[number]["id"];

export const ChannelRawReportView: React.FC<Props> = ({ channel, onBack }) => {
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [daysAgo, setDaysAgo] = useState(1);
  const [activeTab, setActiveTab] = useState<TabId>("overview");

  const loadReport = async (d: number) => {
    setLoading(true);
    try {
      const data = await fetchApi<any>(`/channels/${channel.id}/raw-report?days_ago=${d}`);
      setReport(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReport(daysAgo);
  }, [channel.id, daysAgo]);

  const info = report?.channel_info || {};
  const errors = report?.errors || {};

  const renderSimpleTable = (title: string, headers: string[], rows: any[][], errKey?: string) => (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg overflow-hidden">
      <div className="px-4 py-2.5 border-b border-zinc-800 flex items-center justify-between">
        <h4 className="text-xs font-mono font-semibold text-zinc-200 uppercase tracking-wider">
          {title} <span className="text-zinc-500">[{rows.length} rows]</span>
        </h4>
      </div>
      {errKey && errors[errKey] && (
        <div className="px-4 py-2 bg-amber-500/10 border-b border-amber-500/20 text-xs font-mono text-amber-300 flex items-center gap-2">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          <span>{errors[errKey]}</span>
        </div>
      )}
      {rows.length === 0 ? (
        <div className="px-4 py-6 text-center text-xs font-mono text-zinc-500">(none)</div>
      ) : (
        <div className="overflow-x-auto max-h-[420px]">
          <table className="w-full text-left border-collapse">
            <thead className="sticky top-0 bg-zinc-950 border-b border-zinc-800 text-[11px] font-mono text-zinc-400 uppercase">
              <tr>
                {headers.map((h) => (
                  <th key={h} className="py-2 px-3 whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/60 text-xs font-mono">
              {rows.map((r, i) => (
                <tr key={i} className="hover:bg-zinc-800/30">
                  {r.map((cell, j) => (
                    <td key={j} className="py-1.5 px-3 text-zinc-300 whitespace-nowrap">
                      {cell === null || cell === undefined || cell === "" ? "-" : String(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );

  return (
    <div className="space-y-5">
      {/* Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800 pb-4">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-200 border border-zinc-700 rounded transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Channels Hub</span>
          </button>
          <div>
            <h2 className="text-lg font-bold text-zinc-100">{channel.title}</h2>
            <p className="text-[11px] font-mono text-zinc-400">
              Full Raw Channel Report (Peer ID: {channel.telegram_channel_id})
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={daysAgo}
            onChange={(e) => setDaysAgo(Number(e.target.value))}
            className="bg-zinc-900 border border-zinc-700 text-zinc-200 text-xs font-mono rounded px-2.5 py-1.5"
          >
            <option value={0}>Part B: Today (IST)</option>
            <option value={1}>Part B: Yesterday (IST)</option>
            <option value={2}>Part B: 2 Days Ago (IST)</option>
            <option value={3}>Part B: 3 Days Ago (IST)</option>
          </select>
          <button
            onClick={() => loadReport(daysAgo)}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-200 border border-zinc-700 rounded disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh Live</span>
          </button>
        </div>
      </div>

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-1.5">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={`px-3 py-1.5 rounded text-xs font-mono transition-colors ${
              activeTab === t.id
                ? "bg-zinc-100 text-zinc-950 font-semibold"
                : "bg-zinc-900 text-zinc-400 hover:text-zinc-200 border border-zinc-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      ) : (
        <div className="space-y-5">
          {activeTab === "overview" && (
            <>
              {renderSimpleTable(
                "A1. CHANNEL INFO",
                ["Field", "Value"],
                [
                  ["Title", info.title],
                  ["ID", info.id],
                  ["Username", info.username],
                  ["Members", info.members],
                  ["Admins", info.admins],
                  ["Kicked", info.kicked],
                  ["Banned", info.banned],
                  ["Pending requests", info.pending_requests],
                  ["Can view stats", String(info.can_view_stats)],
                  ["Report time (IST)", info.report_time_ist],
                ],
                "channel_info"
              )}
              {renderSimpleTable(
                "A2. ADMINS",
                ["ID", "Username", "Name", "Role"],
                (report?.admins || []).map((a: any) => [a.id, a.username, a.name, a.role]),
                "admins"
              )}
              {renderSimpleTable(
                "A3. BANNED / KICKED",
                ["ID", "Username", "Name"],
                (report?.kicked_banned || []).map((k: any) => [k.id, k.username, k.name]),
                "kicked_banned"
              )}
              {renderSimpleTable(
                "A4. INVITE LINKS",
                ["Title", "Link", "Admin", "Joined", "Pending", "Needs Approval", "Revoked", "Created (IST)"],
                (report?.invite_links || []).map((l: any) => [
                  l.title, l.link, l.admin, l.joined, l.pending, String(l.needs_approval), String(l.revoked), l.created_ist,
                ]),
                "invite_links"
              )}
            </>
          )}

          {activeTab === "requests" && (
            <>
              {renderSimpleTable(
                "A5. ALL PENDING JOIN REQUESTS",
                ["Requested (IST)", "User", "User ID", "About"],
                (report?.pending_requests || []).map((r: any) => [r.requested_ist, r.user, r.user_id, r.about]),
                "pending_requests"
              )}
              {renderSimpleTable(
                "A6. JOINED / APPROVED PER LINK",
                ["Time (IST)", "Link", "User", "User ID", "Via Request", "Approved By"],
                (report?.joined_per_link || []).map((r: any) => [
                  r.time_ist, r.link, r.user, r.user_id, String(r.via_request), r.approved_by,
                ]),
                "joined_per_link"
              )}
            </>
          )}

          {activeTab === "adminlog" && (
            <>
              {renderSimpleTable(
                "A7. DAY-WISE EVENT COUNTS (Admin Log, last ~48h, IST)",
                ["Date (IST)", "Counts Breakdown"],
                (report?.admin_log_summary || []).map((s: any) => [
                  s.date,
                  Object.entries(s.counts || {})
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(", "),
                ]),
                "admin_log"
              )}
              {renderSimpleTable(
                "A8. ALL EVENTS (Admin Log, newest first, IST)",
                ["Time (IST)", "Event", "User", "By", "Approved By", "Link"],
                (report?.admin_log_events || []).map((ev: any) => [
                  ev.time_ist, ev.event, ev.user, ev.by, ev.approved_by, ev.link,
                ]),
                "admin_log"
              )}
            </>
          )}

          {activeTab === "members" &&
            renderSimpleTable(
              "A9. LATEST 200 MEMBERS (Join Time, IST)",
              ["Joined (IST)", "ID", "Username", "Name", "Invited By ID"],
              (report?.recent_members || []).map((m: any) => [
                m.joined_ist, m.id, m.username, m.name, m.invited_by_id,
              ]),
              "recent_members"
            )}

          {activeTab === "stats" && (
            <>
              {renderSimpleTable(
                "A10. BROADCAST STATS OVERVIEW",
                ["Metric", "Current", "Previous"],
                [
                  ["Followers", report?.stats_overview?.followers_current, report?.stats_overview?.followers_previous],
                  ["Views per post", report?.stats_overview?.views_per_post_current, report?.stats_overview?.views_per_post_previous],
                  ["Shares per post", report?.stats_overview?.shares_per_post_current, report?.stats_overview?.shares_per_post_previous],
                  ["Notifications enabled (%)", report?.stats_overview?.notifications_enabled_pct, "-"],
                  ["Period (UTC)", `${report?.stats_overview?.period_min_utc || "-"} -> ${report?.stats_overview?.period_max_utc || "-"}`, "-"],
                ],
                "stats"
              )}
              {renderSimpleTable(
                "A11. DAILY JOINED / LEFT (Stats Graph, 93 days)",
                ["Date (UTC)", "Joined", "Left"],
                (report?.daily_joined_left || []).map((d: any) => [d.date_utc, d.Joined ?? d.joined ?? 0, d.Left ?? d.left ?? 0])
              )}
              {renderSimpleTable(
                "A12. DAILY GROWTH (93 days)",
                ["Date (UTC)", "Total Followers"],
                (report?.daily_growth || []).map((d: any) => {
                  const val = Object.entries(d).find(([k]) => k !== "date_utc")?.[1];
                  return [d.date_utc, val];
                })
              )}
              {renderSimpleTable(
                "A13. NEW FOLLOWERS BY SOURCE (Total)",
                ["Source", "Total"],
                (report?.new_followers_by_source || []).map((r: any) => [r.name, r.total])
              )}
              {renderSimpleTable(
                "A14. FOLLOWER LANGUAGES",
                ["Language", "Total"],
                (report?.follower_languages || []).map((r: any) => [r.name, r.total])
              )}
              {renderSimpleTable(
                "A15. VIEWS BY SOURCE (Total)",
                ["Source", "Total"],
                (report?.views_by_source || []).map((r: any) => [r.name, r.total])
              )}
            </>
          )}

          {activeTab === "day" && (
            <>
              {renderSimpleTable(
                `B1. SUMMARY FOR ${report?.day_report?.date_ist || ""} (IST)`,
                ["Event", "Count"],
                (report?.day_report?.summary || []).map((s: any) => [s.event, s.count])
              )}
              {renderSimpleTable(
                `B2. ALL EVENTS FOR ${report?.day_report?.date_ist || ""} (Oldest -> Newest, IST)`,
                ["Time (IST)", "Event", "User", "By", "Approved By", "Link"],
                (report?.day_report?.events || []).map((ev: any) => [
                  ev.time_ist, ev.event, ev.user, ev.by, ev.approved_by, ev.link,
                ])
              )}
              {renderSimpleTable(
                `B8. REQUESTS MADE THAT DAY (Still Pending)`,
                ["Time (IST)", "User", "User ID", "About"],
                (report?.day_report?.requests_made || []).map((r: any) => [
                  r.time_ist, r.user, r.user_id, r.about,
                ])
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
};
