import React, { useEffect, useState } from "react";
import { Skeleton } from "../components/common/Skeleton";
import {
  Users,
  Radio,
  UserCheck,
  TrendingUp,
  Cpu,
  ArrowRight,
  ShieldCheck,
  Clock,
  Sparkles,
  UserMinus,
  RefreshCw,
  Percent,
  CheckCircle2,
  Activity,
  Link2,
  ExternalLink,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi } from "../lib/api";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import { MemberEventsSection } from "../components/dashboard/MemberEventsSection";
import type {
  JoinRequestSummary,
  MetaAttributionReport,
  GlobalLifecycleSummary,
} from "../types/api";

interface GlobalInviteLinksOverview {
  total_joined_through_links: number;
  total_pending_requests: number;
  total_active_links: number;
  top_campaign_links: Array<{
    link: string;
    title: string | null;
    usage: number;
    requested: number;
    request_needed: boolean;
    revoked: boolean;
    permanent: boolean;
    created_at: string | null;
    expire_date: string | null;
  }>;
}

export const DashboardView: React.FC = () => {
  const {
    channels,
    selectedChannelId,
    setActiveView,
    showToast,
  } = useApp();
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);
  const [summaries, setSummaries] = useState<JoinRequestSummary[]>([]);
  const [attributions, setAttributions] = useState<MetaAttributionReport[]>([]);
  const [lifecycle, setLifecycle] = useState<GlobalLifecycleSummary | null>(null);
  const [inviteOverview, setInviteOverview] = useState<GlobalInviteLinksOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncingMetrics, setSyncingMetrics] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  const loadOverview = async () => {
    setLoading(true);
    try {
      const dateParams = new URLSearchParams();
      if (dateRange?.start && dateRange?.end) {
        dateParams.set("start_date", dateRange.start);
        dateParams.set("end_date", dateRange.end);
      }
      const dateQueryStr = dateParams.toString();

      const lifeParams = new URLSearchParams(dateParams);
      if (selectedChannelId !== null) {
        lifeParams.set("channel_id", String(selectedChannelId));
      }
      const lifecycleUrl = `/analytics/lifecycle${lifeParams.toString() ? `?${lifeParams.toString()}` : ""}`;
      const summaryUrl = `/join-requests/summary${dateQueryStr ? `?${dateQueryStr}` : ""}`;
      const attrUrl = `/meta/attribution/report${dateQueryStr ? `?${dateQueryStr}` : ""}`;

      const isGlobal = selectedChannelId === null;
      const linksPromise = isGlobal
        ? fetchApi<GlobalInviteLinksOverview>("/channels/invite-links/overview")
        : fetchApi<any>(`/channels/${selectedChannelId}/invite-links`).then((chLinksRes) => ({
            total_joined_through_links: chLinksRes?.total_joined_through_links || 0,
            total_pending_requests: chLinksRes?.total_pending_requests || 0,
            total_active_links: (chLinksRes?.active_links || []).length,
            top_campaign_links: chLinksRes?.active_links || [],
          }));

      const [sumRes, attrRes, lifeRes, linksRes] = await Promise.allSettled([
        fetchApi<any>(summaryUrl),
        fetchApi<any>(attrUrl),
        fetchApi<GlobalLifecycleSummary>(lifecycleUrl),
        linksPromise,
      ]);

      if (sumRes.status === "fulfilled") {
        const data = sumRes.value;
        setSummaries(Array.isArray(data) ? data : data?.items || []);
      }
      if (attrRes.status === "fulfilled") {
        const data = attrRes.value;
        setAttributions(Array.isArray(data) ? data : data?.items || []);
      }
      if (lifeRes.status === "fulfilled") {
        setLifecycle(lifeRes.value || null);
      }
      if (linksRes.status === "fulfilled") {
        setInviteOverview(linksRes.value || null);
      }
    } finally {
      setLoading(false);
      setRefreshKey((k) => k + 1);
    }
  };

  useEffect(() => {
    loadOverview();
  }, [selectedChannelId, dateRange]);

  const handleSyncLiveMetrics = async () => {
    setSyncingMetrics(true);
    try {
      const res = await postApi<GlobalLifecycleSummary>(
        "/analytics/lifecycle/sync",
        undefined,
        { timeout: 180000 }
      );
      setLifecycle(res);
      showToast("Live Telegram member counts and leave events synced", "success");
      await loadOverview();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to sync live metrics", "error");
    } finally {
      setSyncingMetrics(false);
      setRefreshKey((k) => k + 1);
    }
  };

  // Aggregate metrics
  const totalPending = summaries.reduce((acc, s) => acc + s.pending_count, 0);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Top Banner / Headline */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">System Overview</h1>
            <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-zinc-900 text-zinc-300 border border-zinc-800">
              {selectedChannelId !== null
                ? channels.find((c) => c.id === selectedChannelId)?.title || "Channel View"
                : `Global View (${channels.length} Channels)`}
            </span>
          </div>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Telegram channel lifecycle, retention funnel, and automated CRM operations
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {/* Timeframe Date Range Picker */}
          <div className="w-56 sm:w-64">
            <DateRangePicker
              value={dateRange}
              onChange={(range) => setDateRange(range as DateRangeValue | null)}
              placeholder="All-time overview"
            />
          </div>

          <button
            onClick={handleSyncLiveMetrics}
            disabled={syncingMetrics}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors disabled:opacity-50"
            title="Sync member counts and churn from MTProto"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncingMetrics ? "animate-spin" : ""}`} />
            <span>{syncingMetrics ? "Auditing MTProto..." : "Sync Live Retention"}</span>
          </button>
          <button
            onClick={() => setActiveView("requests")}
            className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors"
          >
            <UserCheck className="w-3.5 h-3.5 text-zinc-900" />
            <span>Process Requests ({totalPending})</span>
          </button>
        </div>
      </div>

      {/* Primary Lifecycle & Retention KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
        {/* Gross Historical Joins */}
        <div className="bg-zinc-900/60 border border-zinc-800 rounded p-4 space-y-1">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span>Total Joined (Gross)</span>
            <UserCheck className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-zinc-100">
            {loading ? <Skeleton className="h-7 w-20 my-0.5" /> : (lifecycle?.total_joined_historical ?? "—")}
          </div>
          <div className="text-[11px] text-zinc-400 font-mono">
            All-time approved subscribers
          </div>
        </div>

        {/* Joined Through Link */}
        <div className="bg-zinc-900/60 border border-zinc-800 rounded p-4 space-y-1">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span>Joined Through Link</span>
            <Link2 className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-zinc-100">
            {loading ? (
              <Skeleton className="h-7 w-20 my-0.5" />
            ) : dateRange?.start && dateRange?.end ? (
              lifecycle?.total_joined_through_links ?? 0
            ) : (
              inviteOverview?.total_joined_through_links ?? "—"
            )}
          </div>
          <div className="text-[11px] text-zinc-400 font-mono">
            {dateRange?.start && dateRange?.end
              ? "Approved link joins in selected period"
              : `${inviteOverview?.total_active_links ?? 0} active tracked campaign links`}
          </div>
        </div>

        {/* Current Active Subscribers */}
        <div className="bg-zinc-900/60 border border-zinc-800 rounded p-4 space-y-1">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span>Active Subscribers</span>
            <Radio className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-zinc-100">
            {loading ? <Skeleton className="h-7 w-20 my-0.5" /> : (lifecycle?.total_current_active_members ?? "—")}
          </div>
          <div className="text-[11px] text-zinc-400 font-mono">
            {lifecycle?.overall_retention_rate_pct ?? 100}% current retention
          </div>
        </div>

        {/* Members Left / Churned */}
        <div className="bg-zinc-900/60 border border-zinc-800 rounded p-4 space-y-1">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span>Left Channel (Churned)</span>
            <UserMinus className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-zinc-100">
            {loading ? <Skeleton className="h-7 w-20 my-0.5" /> : (lifecycle?.total_left_channel ?? "—")}
          </div>
          <div className="text-[11px] text-zinc-400 font-mono">
            {lifecycle?.overall_churn_rate_pct ?? 0}% attrition rate
          </div>
        </div>

        {/* Pending Join Requests (Replaces Active Leads Pipeline) */}
        <div
          onClick={() => setActiveView("requests")}
          className="bg-zinc-900/60 border border-zinc-800 hover:border-zinc-700 transition-colors cursor-pointer rounded p-4 space-y-1"
          title="Click to view and process pending requests"
        >
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span>Pending Requests</span>
            <Clock className="w-4 h-4 text-zinc-400" />
          </div>
          <div className="text-2xl font-bold font-mono text-zinc-100">
            {loading
              ? "—"
              : dateRange?.start && dateRange?.end
              ? (lifecycle?.total_pending_join_requests ?? totalPending ?? 0)
              : (inviteOverview?.total_pending_requests ??
                 lifecycle?.total_pending_join_requests ??
                 totalPending ??
                 0)}
          </div>
          <div className="text-[11px] text-zinc-400 font-mono">
            Awaiting admin approval →
          </div>
        </div>
      </div>

      {/* Retention vs Churn Progress Visual Bar */}
      {lifecycle &&
        (lifecycle.total_joined_historical > 0 ||
          lifecycle.total_current_active_members > 0 ||
          lifecycle.total_left_channel > 0) && (
        <div className="bg-zinc-900/40 border border-zinc-800 rounded p-4 space-y-3">
          <div className="flex items-center justify-between text-xs font-mono">
            <span className="font-semibold text-zinc-200 uppercase tracking-wider text-[11px]">
              Channel Retention & Attrition Breakdown
            </span>
            <div className="flex items-center gap-4 text-zinc-400 text-[11px]">
              <span className="flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-zinc-200"></span>
                <span>Active Retained: {lifecycle.overall_retention_rate_pct}%</span>
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-zinc-600"></span>
                <span>Left / Churned: {lifecycle.overall_churn_rate_pct}%</span>
              </span>
            </div>
          </div>

          {/* Minimalist Bar */}
          <div className="h-2.5 w-full bg-zinc-800 rounded overflow-hidden flex">
            <div
              style={{ width: `${lifecycle.overall_retention_rate_pct}%` }}
              className="bg-zinc-200 transition-all duration-500"
            />
            <div
              style={{ width: `${lifecycle.overall_churn_rate_pct}%` }}
              className="bg-zinc-600 transition-all duration-500"
            />
          </div>

          <div className="flex items-center justify-between text-[11px] font-mono text-zinc-400 pt-1">
            <span>{lifecycle.total_current_active_members} Retained Members</span>
            <span>{lifecycle.total_left_channel} Departed Users</span>
          </div>
        </div>
      )}

      <MemberEventsSection
        selectedChannelId={selectedChannelId}
        startDate={dateRange?.start ?? undefined}
        endDate={dateRange?.end ?? undefined}
        channels={channels}
        refreshKey={refreshKey}
        parentLoading={loading || syncingMetrics}
      />
    </div>
  );
};
