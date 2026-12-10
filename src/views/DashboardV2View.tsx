import React, { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  ChevronDown,
  ChevronUp,
  Download,
  Link2,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, patchApi, postApi } from "../lib/api";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import { Skeleton } from "../components/common/Skeleton";

interface FilterOptions {
  channels: Array<{ id: number; title: string; member_count: number }>;
  ad_accounts: Array<{ ad_account_id: string; name: string; currency?: string }>;
  campaigns: Array<{ campaign_id: string; name: string; ad_account_id: string; status?: string }>;
  invite_links: Array<{ link: string; title: string; usage: number; requested: number }>;
}

export const DashboardV2View: React.FC = () => {
  const { selectedChannelId, showToast } = useApp();

  // Global V2 Filters (Channel comes from top-bar selectedChannelId)
  const [adAccountId, setAdAccountId] = useState<string>("");
  const [campaignId, setCampaignId] = useState<string>("");
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);

  const [filters, setFilters] = useState<FilterOptions>({
    channels: [],
    ad_accounts: [],
    campaigns: [],
    invite_links: [],
  });

  // Mapping Builder State (inherits selectedChannelId & adAccountId)
  const [mapInviteLink, setMapInviteLink] = useState<string>("");
  const [mapCampaignId, setMapCampaignId] = useState<string>("");
  const [savingMap, setSavingMap] = useState(false);

  // Overview & Daily Table State
  const [overview, setOverview] = useState<any>(null);
  const [daily, setDaily] = useState<{ total: number; items: any[] }>({ total: 0, items: [] });
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [tableOpen, setTableOpen] = useState(false);
  const pageSize = 20;

  const loadFilters = useCallback(async () => {
    const p = new URLSearchParams();
    if (adAccountId) p.set("ad_account_id", adAccountId);
    if (selectedChannelId !== null) p.set("channel_id", String(selectedChannelId));
    const data = await fetchApi<FilterOptions>(`/dashboard-v2/filters?${p.toString()}`);
    setFilters(data);
  }, [adAccountId, selectedChannelId]);

  useEffect(() => {
    loadFilters();
    setMapInviteLink("");
  }, [loadFilters]);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (selectedChannelId !== null) p.set("channel_id", String(selectedChannelId));
      if (adAccountId) p.set("ad_account_id", adAccountId);
      if (campaignId) p.set("campaign_id", campaignId);
      if (dateRange?.start && dateRange?.end) {
        p.set("start_date", dateRange.start);
        p.set("end_date", dateRange.end);
      }

      const dp = new URLSearchParams(p);
      if (search.trim()) dp.set("search", search.trim());
      dp.set("page", String(page));
      dp.set("page_size", String(pageSize));

      const [ovRes, dailyRes] = await Promise.all([
        fetchApi<any>(`/dashboard-v2/overview?${p.toString()}`),
        fetchApi<{ total: number; items: any[] }>(`/dashboard-v2/daily-performance?${dp.toString()}`),
      ]);
      setOverview(ovRes);
      setDaily(dailyRes);
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to load Dashboard V2", "error");
    } finally {
      setLoading(false);
    }
  }, [selectedChannelId, adAccountId, campaignId, dateRange, search, page, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSaveMapping = async () => {
    if (selectedChannelId === null) {
      showToast("Please select a specific Telegram Channel in the top bar first", "error");
      return;
    }
    if (!mapInviteLink || !mapCampaignId) {
      showToast("Select Invite Link and Campaign", "error");
      return;
    }
    const campObj = filters.campaigns.find((c) => c.campaign_id === mapCampaignId);
    const resolvedAccountId = adAccountId || campObj?.ad_account_id || "";
    if (!resolvedAccountId) {
      showToast("Could not determine Ad Account for selected campaign", "error");
      return;
    }
    setSavingMap(true);
    try {
      const linkObj = filters.invite_links.find((l) => l.link === mapInviteLink);
      await postApi("/dashboard-v2/mappings", {
        ad_account_id: resolvedAccountId,
        campaign_id: mapCampaignId,
        channel_id: selectedChannelId,
        invite_link: mapInviteLink,
        invite_link_title: linkObj?.title || mapInviteLink,
      });
      showToast("Campaign-to-Invite-Link mapping saved", "success");
      setMapInviteLink("");
      setMapCampaignId("");
      await loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to save mapping", "error");
    } finally {
      setSavingMap(false);
    }
  };

  const handleUnmap = async (mappingId: number) => {
    try {
      await patchApi(`/dashboard-v2/mappings/${mappingId}/unmap`);
      showToast("Mapping unmapped (historical attribution preserved)", "success");
      await loadData();
    } catch {
      showToast("Failed to unmap", "error");
    }
  };

  const exportCsv = () => {
    if (!daily.items.length) return;
    const headers = Object.keys(daily.items[0]);
    const csv = [
      headers.join(","),
      ...daily.items.map((row) => headers.map((h) => JSON.stringify(row[h] ?? "")).join(",")),
    ].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "dashboard_v2_daily_performance.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const tg = overview?.telegram_kpis || {};
  const meta = overview?.meta_kpis || {};
  const cards: any[] = overview?.mapping_cards || [];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header & Dependent Filters */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-zinc-800">
        <div>
          <h1 className="text-xl font-bold text-zinc-100 flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-emerald-400" />
            <span>Dashboard V2: Meta Ads × Telegram</span>
          </h1>
          <p className="text-xs text-zinc-400">
            Independent attribution, invite-link mapping &amp; cost comparison
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={adAccountId}
            onChange={(e) => {
              setAdAccountId(e.target.value);
              setCampaignId("");
              setMapCampaignId("");
              setPage(1);
            }}
            className="bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs rounded px-2.5 py-1.5"
          >
            <option value="">All Ad Accounts</option>
            {filters.ad_accounts.map((a) => (
              <option key={a.ad_account_id} value={a.ad_account_id}>{a.name}</option>
            ))}
          </select>

          <select
            value={campaignId}
            onChange={(e) => {
              setCampaignId(e.target.value);
              setPage(1);
            }}
            disabled={!adAccountId}
            className="bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs rounded px-2.5 py-1.5 max-w-[200px] disabled:opacity-50"
          >
            <option value="">{adAccountId ? "All Campaigns" : "Select Ad Account first"}</option>
            {filters.campaigns.map((cp) => (
              <option key={cp.campaign_id} value={cp.campaign_id}>{cp.name}</option>
            ))}
          </select>

          <DateRangePicker value={dateRange} onChange={(v) => { setDateRange(typeof v === "string" ? null : v); setPage(1); }} />
        </div>
      </div>

      {/* 9 Telegram Performance Cards */}
      <div className="space-y-2">
        <h2 className="text-xs font-mono uppercase tracking-wider text-zinc-400">
          Telegram Performance
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {[
            { label: "Active Subscribers", val: tg.current_active_subscribers },
            { label: "Total Join Requests", val: tg.total_join_requests },
            { label: "Approved Requests", val: tg.approved_requests },
            { label: "Pending Requests", val: tg.pending_requests },
            { label: "Actual Joins", val: tg.actual_successful_joins },
            { label: "Members Left", val: tg.members_who_left },
            { label: "Removed / Banned", val: tg.members_removed_banned },
            { label: "Ad-Attributed Joins", val: tg.ad_attributed_joins },
            { label: "Direct / Unattributed", val: tg.direct_unattributed_joins },
          ].map((k) => (
            <div key={k.label} className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-3">
              <div className="text-[11px] text-zinc-400">{k.label}</div>
              <div className="text-xl font-bold font-mono text-zinc-100 mt-1">
                {loading ? <Skeleton className="h-6 w-16" /> : (k.val ?? 0).toLocaleString()}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 4 Meta Performance Cards */}
      <div className="space-y-2">
        <h2 className="text-xs font-mono uppercase tracking-wider text-zinc-400">
          Meta Ads Performance
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            {
              label: dateRange?.start && dateRange?.end ? "Daily Budget" : "Total Amount Spent",
              val: `₹${(meta.total_amount_spent ?? 0).toLocaleString()}`,
            },
            { label: "Landing Page Views", val: (meta.landing_page_views ?? 0).toLocaleString() },
            { label: "Meta Subscribe Actions", val: (meta.meta_subscribe_actions ?? 0).toLocaleString() },
            { label: "Meta CPR", val: `₹${(meta.meta_cpr ?? 0).toLocaleString()}` },
          ].map((k) => (
            <div key={k.label} className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-3">
              <div className="text-[11px] text-zinc-400">{k.label}</div>
              <div className="text-xl font-bold font-mono text-zinc-100 mt-1">
                {loading ? <Skeleton className="h-6 w-20" /> : k.val}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Campaign-to-Invite-Link Mapping Section */}
      <div className="bg-zinc-900/50 border border-zinc-800 rounded-xl p-4 space-y-4">
        <div className="flex items-center gap-2">
          <Link2 className="w-4 h-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-zinc-100">
            Campaign-to-Invite-Link Mapping
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
          <select
            value={mapInviteLink}
            onChange={(e) => setMapInviteLink(e.target.value)}
            disabled={selectedChannelId === null}
            className="bg-zinc-950 border border-zinc-800 text-zinc-200 text-xs rounded px-2.5 py-2 disabled:opacity-50"
          >
            <option value="">
              {selectedChannelId === null
                ? "Select a Channel in top bar first"
                : "1. Select Invite Link"}
            </option>
            {filters.invite_links.map((l) => (
              <option key={l.link} value={l.link}>{l.title} ({l.usage} joined)</option>
            ))}
          </select>

          <select
            value={mapCampaignId}
            onChange={(e) => setMapCampaignId(e.target.value)}
            disabled={!adAccountId}
            className="bg-zinc-950 border border-zinc-800 text-zinc-200 text-xs rounded px-2.5 py-2 disabled:opacity-50"
          >
            <option value="">
              {adAccountId ? "2. Select Campaign" : "Select Ad Account first"}
            </option>
            {filters.campaigns.map((cp) => (
              <option key={cp.campaign_id} value={cp.campaign_id}>{cp.name}</option>
            ))}
          </select>

          <button
            onClick={handleSaveMapping}
            disabled={savingMap || selectedChannelId === null}
            className="flex items-center justify-center gap-1.5 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded px-3 py-2 disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{savingMap ? "Saving..." : "Save Mapping"}</span>
          </button>
        </div>

        {/* Compact Mapping Performance Cards (Left: Info, Right: 2-part Meta CPR / Telegram CPR) */}
        {cards.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 pt-2">
            {cards.map((c) => (
              <div
                key={c.mapping_id}
                className="bg-zinc-950/60 border border-zinc-800 rounded-lg flex items-stretch justify-between overflow-hidden"
              >
                <div className="p-3 flex flex-col justify-between min-w-0 flex-1">
                  <div>
                    <div className="text-sm font-semibold text-zinc-100 truncate">{c.campaign_name}</div>
                    <div className="text-[11px] font-mono text-zinc-400 truncate">
                      {c.ad_account_name} → {c.channel_title}
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-2 mt-2">
                    <span className="text-[11px] font-mono text-emerald-400 truncate">
                      {c.invite_link_title}
                    </span>
                    <button
                      onClick={() => handleUnmap(c.mapping_id)}
                      className="p-1 text-zinc-400 hover:text-rose-400 border border-zinc-800 rounded shrink-0"
                      title="Unmap campaign"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>

                <div className="w-28 border-l border-zinc-800 flex flex-col divide-y divide-zinc-800 shrink-0 font-mono">
                  <div className="flex-1 px-3 py-2 flex flex-col justify-center">
                    <span className="text-[9px] uppercase text-zinc-500">Meta CPR</span>
                    <span className="text-sm font-bold text-zinc-100">₹{c.meta_cpr}</span>
                  </div>
                  <div className="flex-1 px-3 py-2 flex flex-col justify-center">
                    <span className="text-[9px] uppercase text-zinc-500">Telegram CPR</span>
                    <span className="text-sm font-bold text-emerald-400">₹{c.telegram_cpr}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Collapsible Daily Performance Table (hidden by default, opens top-to-down on click) */}
      <div className="bg-zinc-900/50 border border-zinc-800 rounded-xl p-4 space-y-3">
        <div
          onClick={() => setTableOpen((v) => !v)}
          className="flex flex-wrap items-center justify-between gap-2 cursor-pointer select-none"
        >
          <div className="flex items-center gap-2">
            {tableOpen ? (
              <ChevronUp className="w-4 h-4 text-zinc-400" />
            ) : (
              <ChevronDown className="w-4 h-4 text-zinc-400" />
            )}
            <h2 className="text-sm font-semibold text-zinc-100">Daily Performance Table</h2>
            <span className="text-[11px] font-mono text-zinc-500">({daily.total} rows)</span>
          </div>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setTableOpen((v) => !v);
            }}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-200 border border-zinc-800 rounded"
          >
            {tableOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            <span>{tableOpen ? "Collapse" : "Expand Table"}</span>
          </button>
        </div>

        {tableOpen && (
          <div className="space-y-3 pt-2 border-t border-zinc-800">
            <div className="flex flex-wrap items-center justify-end gap-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-zinc-500 absolute left-2.5 top-2" />
                <input
                  value={search}
                  onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                  placeholder="Search date or campaign..."
                  className="bg-zinc-950 border border-zinc-800 rounded pl-8 pr-3 py-1 text-xs text-zinc-200"
                />
              </div>
              <button
                onClick={exportCsv}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-200 border border-zinc-800 rounded"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Export CSV</span>
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs font-mono">
                <thead>
                  <tr className="border-b border-zinc-800 text-[10px] uppercase text-zinc-400">
                    <th className="py-2 px-2">Date</th>
                    <th className="py-2 px-2">Campaign</th>
                    <th className="py-2 px-2 text-right">Budget</th>
                    <th className="py-2 px-2 text-right">Spend</th>
                    <th className="py-2 px-2 text-right">Meta Subs</th>
                    <th className="py-2 px-2 text-right">Meta CPR</th>
                    <th className="py-2 px-2 text-right">LP Views</th>
                    <th className="py-2 px-2 text-right">TG Reqs</th>
                    <th className="py-2 px-2 text-right">Approved</th>
                    <th className="py-2 px-2 text-right">Joins</th>
                    <th className="py-2 px-2 text-right">Ad Joins</th>
                    <th className="py-2 px-2 text-right">Direct</th>
                    <th className="py-2 px-2 text-right">Left</th>
                    <th className="py-2 px-2 text-right">Removed</th>
                    <th className="py-2 px-2 text-right">TG CPR</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-800/60">
                  {daily.items.length === 0 ? (
                    <tr>
                      <td colSpan={15} className="py-8 text-center text-zinc-500">
                        No daily performance rows found.
                      </td>
                    </tr>
                  ) : (
                    daily.items.map((r, i) => (
                      <tr key={`${r.date}-${r.campaign}-${i}`} className="hover:bg-zinc-800/30">
                        <td className="py-2 px-2 text-zinc-300">{r.date}</td>
                        <td className="py-2 px-2 text-zinc-200">{r.campaign}</td>
                        <td className="py-2 px-2 text-right">₹{r.daily_budget}</td>
                        <td className="py-2 px-2 text-right">₹{r.amount_spent}</td>
                        <td className="py-2 px-2 text-right">{r.meta_subscribes}</td>
                        <td className="py-2 px-2 text-right">₹{r.meta_cpr}</td>
                        <td className="py-2 px-2 text-right">{r.landing_page_views}</td>
                        <td className="py-2 px-2 text-right">{r.telegram_join_requests}</td>
                        <td className="py-2 px-2 text-right">{r.approved_requests}</td>
                        <td className="py-2 px-2 text-right text-emerald-400">{r.actual_joins}</td>
                        <td className="py-2 px-2 text-right">{r.ad_attributed_joins}</td>
                        <td className="py-2 px-2 text-right">{r.direct_joins}</td>
                        <td className="py-2 px-2 text-right text-amber-400">{r.left_members}</td>
                        <td className="py-2 px-2 text-right">{r.removed_members}</td>
                        <td className="py-2 px-2 text-right">₹{r.telegram_cpr}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between text-xs text-zinc-400 pt-2">
              <span>Total: {daily.total} rows</span>
              <div className="flex items-center gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="px-2.5 py-1 border border-zinc-800 rounded disabled:opacity-40"
                >
                  Prev
                </button>
                <span>Page {page}</span>
                <button
                  disabled={page * pageSize >= daily.total}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-2.5 py-1 border border-zinc-800 rounded disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
