import React, { useState, useEffect, useCallback, useMemo, useRef } from "react";
import {
  FlaskConical,
  RefreshCw,
  Save,
  Trash2,
  RotateCcw,
  Search,
  X,
  Radio,
  ArrowRight,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi, deleteApi } from "../lib/api";
import { formatCurrency } from "../lib/currency";
import { formatIST } from "../lib/dateUtils";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import { TablePagination } from "../components/common/TablePagination";
import { StatCardsSkeleton, TableSkeleton } from "../components/common/Skeleton";
import type {
  MetaAdAccountItem,
  MetaAdItem,
  MetaAdSetItem,
  MetaCampaignItem,
  PlaygroundEvaluationResult,
  PlaygroundSnapshotItem,
} from "../types/api";

type HierarchyLevel = "campaign" | "adset" | "ad";

export const PlaygroundView: React.FC = () => {
  const { channels, showToast } = useApp();

  // Accounts & Hierarchy items for Step 1 selector
  const [accounts, setAccounts] = useState<MetaAdAccountItem[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState<string>("");
  const [entityLevel, setEntityLevel] = useState<HierarchyLevel>("campaign");
  const [campaigns, setCampaigns] = useState<MetaCampaignItem[]>([]);
  const [adsets, setAdsets] = useState<MetaAdSetItem[]>([]);
  const [ads, setAds] = useState<MetaAdItem[]>([]);
  const [loadingCampaigns, setLoadingCampaigns] = useState(false);
  const [campaignFilter, setCampaignFilter] = useState("");

  // Step 1 -> Step 2 -> Step 3 Controls
  const [selectedCampaignId, setSelectedCampaignId] = useState<string>("");
  const [selectedChannelId, setSelectedChannelId] = useState<string>("");
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);

  // Live calculation state
  const [evaluation, setEvaluation] = useState<PlaygroundEvaluationResult | null>(null);
  const [evaluating, setEvaluating] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);
  const evalSeqRef = useRef(0);

  // Save snapshot state
  const [snapshotTitle, setSnapshotTitle] = useState("");
  const [snapshotNotes, setSnapshotNotes] = useState("");
  const hasCustomTitleRef = useRef(false);
  const [saving, setSaving] = useState(false);

  // Saved snapshots history state
  const [snapshots, setSnapshots] = useState<PlaygroundSnapshotItem[]>([]);
  const [loadingSnapshots, setLoadingSnapshots] = useState(false);
  const [snapSearch, setSnapSearch] = useState("");
  const [snapPage, setSnapPage] = useState(1);
  const [snapPageSize, setSnapPageSize] = useState(20);
  const [snapTotal, setSnapTotal] = useState(0);
  const [snapTotalPages, setSnapTotalPages] = useState(1);

  // Load accounts upfront
  useEffect(() => {
    (async () => {
      try {
        const accRes = await fetchApi<any>("/meta/accounts?page=1&page_size=100");
        setAccounts(Array.isArray(accRes) ? accRes : accRes?.items || []);
      } catch (err: any) {
        showToast(err?.message || "Failed to load Meta Ad Accounts", "error");
      }
    })();
  }, [showToast]);

  // Load Campaigns, Ad Sets & Ads strictly for the selected Ad Account
  const loadCampaignOptions = useCallback(async () => {
    if (!selectedAccountId) {
      setCampaigns([]);
      setAdsets([]);
      setAds([]);
      return;
    }
    setLoadingCampaigns(true);
    try {
      const accParam = `&ad_account_id=${encodeURIComponent(selectedAccountId)}`;
      const [campRes, adsetRes, adRes] = await Promise.allSettled([
        fetchApi<any>(`/meta/campaigns?page=1&page_size=100${accParam}`),
        fetchApi<any>(`/meta/adsets?page=1&page_size=100${accParam}`),
        fetchApi<any>(`/meta/ads?page=1&page_size=100${accParam}`),
      ]);
      if (campRes.status === "fulfilled") {
        setCampaigns(Array.isArray(campRes.value) ? campRes.value : campRes.value?.items || []);
      }
      if (adsetRes.status === "fulfilled") {
        setAdsets(Array.isArray(adsetRes.value) ? adsetRes.value : adsetRes.value?.items || []);
      }
      if (adRes.status === "fulfilled") {
        setAds(Array.isArray(adRes.value) ? adRes.value : adRes.value?.items || []);
      }
    } catch (err: any) {
      showToast(err?.message || "Failed to load Meta hierarchy options", "error");
    } finally {
      setLoadingCampaigns(false);
    }
  }, [selectedAccountId, showToast]);

  useEffect(() => {
    loadCampaignOptions();
  }, [loadCampaignOptions]);

  const entityOptions = useMemo(() => {
    const raw =
      entityLevel === "campaign"
        ? campaigns.map((c) => ({
            id: c.campaign_id,
            name: c.name,
            accountId: c.ad_account_id,
            suggestedChannelId: c.associated_channel_id,
          }))
        : entityLevel === "adset"
        ? adsets.map((s) => ({
            id: s.adset_id,
            name: s.name,
            accountId: s.ad_account_id,
            suggestedChannelId: s.effective_channel_id ?? s.associated_channel_id,
          }))
        : ads.map((a) => ({
            id: a.ad_id,
            name: a.name,
            accountId: a.ad_account_id,
            suggestedChannelId: a.effective_channel_id ?? a.associated_channel_id,
          }));

    const term = campaignFilter.trim().toLowerCase();
    return raw.filter((item) => {
      if (selectedAccountId && item.accountId !== selectedAccountId) return false;
      if (!term) return true;
      return item.name.toLowerCase().includes(term) || item.id.toLowerCase().includes(term);
    });
  }, [entityLevel, campaigns, adsets, ads, selectedAccountId, campaignFilter]);

  const loadSnapshots = useCallback(async () => {
    setLoadingSnapshots(true);
    try {
      const searchParam = snapSearch.trim()
        ? `&search=${encodeURIComponent(snapSearch.trim())}`
        : "";
      const res = await fetchApi<any>(
        `/meta/playground/snapshots?page=${snapPage}&page_size=${snapPageSize}${searchParam}`
      );
      const items = Array.isArray(res) ? res : res?.items || [];
      const totalCount = res?.total ?? items.length;
      const pagesCount = res?.total_pages ?? Math.max(1, Math.ceil(totalCount / snapPageSize));
      setSnapshots(items);
      setSnapTotal(totalCount);
      setSnapTotalPages(pagesCount);
    } catch (err: any) {
      showToast(err?.message || "Failed to load saved snapshots", "error");
    } finally {
      setLoadingSnapshots(false);
    }
  }, [snapPage, snapPageSize, snapSearch, showToast]);

  useEffect(() => {
    loadSnapshots();
  }, [loadSnapshots]);

  const runEvaluation = useCallback(
    async (forceRefresh = false) => {
      if (!selectedCampaignId || !selectedChannelId) {
        setEvaluation(null);
        setEvalError(null);
        return;
      }

      const seq = ++evalSeqRef.current;
      setEvaluating(true);
      setEvalError(null);

      try {
        const res = await postApi<PlaygroundEvaluationResult>("/meta/playground/evaluate", {
          level: entityLevel,
          entity_id: selectedCampaignId,
          campaign_id: selectedCampaignId,
          channel_id: Number(selectedChannelId),
          start_date: dateRange?.start || null,
          end_date: dateRange?.end || null,
          refresh: forceRefresh,
        });

        if (evalSeqRef.current !== seq) return;
        setEvaluation(res);

        if (!hasCustomTitleRef.current) {
          const scope =
            res.date_start && res.date_end
              ? `${res.date_start} → ${res.date_end}`
              : "All-Time";
          setSnapshotTitle(`${res.entity_name || res.campaign_name} × ${res.channel_title} (${scope})`);
        }
      } catch (err: any) {
        if (evalSeqRef.current !== seq) return;
        const msg =
          err?.response?.data?.message || err?.message || "Failed to evaluate playground metrics";
        setEvalError(msg);
        showToast(msg, "error");
      } finally {
        if (evalSeqRef.current === seq) {
          setEvaluating(false);
        }
      }
    },
    [entityLevel, selectedCampaignId, selectedChannelId, dateRange, showToast]
  );

  useEffect(() => {
    runEvaluation(false);
  }, [runEvaluation]);

  const handleCampaignSelect = (entityId: string) => {
    setSelectedCampaignId(entityId);
    hasCustomTitleRef.current = false;
    if (entityId && !selectedChannelId) {
      const matched = entityOptions.find((o) => o.id === entityId);
      if (matched?.suggestedChannelId) {
        setSelectedChannelId(String(matched.suggestedChannelId));
      }
    }
  };

  const handleSaveSnapshot = async () => {
    if (!evaluation) return;
    setSaving(true);
    try {
      await postApi("/meta/playground/snapshots", {
        title: snapshotTitle.trim() || null,
        notes: snapshotNotes.trim() || null,
        campaign_id: evaluation.campaign_id,
        campaign_name: evaluation.campaign_name,
        channel_id: evaluation.channel_id,
        channel_title: evaluation.channel_title,
        date_start: evaluation.date_start || null,
        date_end: evaluation.date_end || null,
        is_live_data: evaluation.is_live_data,
        currency: evaluation.currency,
        total_spend: evaluation.total_spend,
        total_impressions: evaluation.total_impressions,
        total_reach: evaluation.total_reach,
        total_clicks: evaluation.total_clicks,
        ctr_pct: evaluation.ctr_pct,
        primary_results: evaluation.primary_results,
        primary_result_label: evaluation.primary_result_label,
        cost_per_result: evaluation.cost_per_result,
        total_join_requests: evaluation.total_join_requests,
        total_pending_requests: evaluation.total_pending_requests,
        total_approved_members: evaluation.total_approved_members,
        total_declined_requests: evaluation.total_declined_requests,
      });

      showToast("Calculated result saved to snapshot history", "success");
      setSnapshotNotes("");
      hasCustomTitleRef.current = false;
      setSnapPage(1);
      loadSnapshots();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to save snapshot", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleLoadSnapshot = (snap: PlaygroundSnapshotItem) => {
    if (!snap.channel_id) {
      showToast("Original channel no longer exists; please pick an active channel.", "error");
      return;
    }
    hasCustomTitleRef.current = false;
    setCampaignFilter("");
    setSelectedCampaignId(snap.campaign_id);
    setSelectedChannelId(String(snap.channel_id));
    if (snap.date_start && snap.date_end) {
      setDateRange({ start: snap.date_start, end: snap.date_end });
    } else {
      setDateRange(null);
    }
    showToast(`Loaded controls from "${snap.title}"`, "info");
  };

  const handleDeleteSnapshot = async (snapshotId: number) => {
    const confirmed = window.confirm("Delete this saved playground snapshot?");
    if (!confirmed) return;
    try {
      await deleteApi(`/meta/playground/snapshots/${snapshotId}`);
      showToast("Snapshot deleted", "success");
      loadSnapshots();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to delete snapshot", "error");
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div className="flex items-start gap-3">
          <div className="p-2 rounded bg-zinc-900 border border-zinc-800 text-zinc-200 mt-0.5">
            <FlaskConical className="w-4 h-4" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
              Dynamic Control Playground
            </h1>
            <p className="text-xs text-zinc-400 font-mono mt-0.5">
              Select a Meta campaign, Telegram channel, and date range to preview live attribution presets and save snapshots
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => runEvaluation(true)}
          disabled={evaluating || !selectedCampaignId || !selectedChannelId}
          className="flex items-center gap-2 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors disabled:opacity-50"
          title="Force refresh live Meta Graph & Telegram counts"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${evaluating ? "animate-spin" : ""}`} />
          <span>{evaluating ? "Evaluating..." : "Recalculate Live"}</span>
        </button>
      </div>

      {/* Step 1 -> Step 2 -> Step 3 Controls */}
      <div className="bg-zinc-900/40 border border-zinc-800 rounded p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-wider text-zinc-400">
            <span>Step-by-Step Control Pipeline</span>
            <ArrowRight className="w-3 h-3 text-zinc-600" />
            <span className="text-zinc-500">Non-destructive live calculation</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedAccountId}
              onChange={(e) => {
                setSelectedAccountId(e.target.value);
                setSelectedCampaignId("");
                setEvaluation(null);
                hasCustomTitleRef.current = false;
              }}
              className="bg-zinc-950 border border-zinc-800 text-zinc-200 rounded px-2.5 py-1 text-[11px] font-mono focus:outline-none focus:border-zinc-600 cursor-pointer"
            >
              <option value="">— Select Ad Account —</option>
              {accounts.map((acc) => (
                <option key={acc.account_id} value={acc.account_id}>
                  {acc.name} ({acc.currency})
                </option>
              ))}
            </select>

            <div className="inline-flex rounded border border-zinc-800 bg-zinc-950 p-0.5 text-[11px] font-mono">
              {(["campaign", "adset", "ad"] as HierarchyLevel[]).map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => {
                    setEntityLevel(lvl);
                    setSelectedCampaignId("");
                    hasCustomTitleRef.current = false;
                  }}
                  className={`px-2 py-0.5 rounded transition-colors ${
                    entityLevel === lvl
                      ? "bg-zinc-100 text-zinc-950 font-semibold"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  {lvl === "campaign" ? "Campaign" : lvl === "adset" ? "Ad Set" : "Ad"}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Step 1: Campaign / Ad Set / Ad Selector */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-mono uppercase text-zinc-300">
                1. Meta {entityLevel === "campaign" ? "Campaign" : entityLevel === "adset" ? "Ad Set" : "Ad"}
              </label>
              <span className="text-[10px] font-mono text-zinc-500">
                {loadingCampaigns ? "Loading..." : `${entityOptions.length} shown`}
              </span>
            </div>
            <div className="relative">
              <Search className="w-3 h-3 absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-500" />
              <input
                type="text"
                placeholder={`Filter ${entityLevel} by name or ID...`}
                value={campaignFilter}
                onChange={(e) => setCampaignFilter(e.target.value)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded pl-7 pr-7 py-1 text-[11px] font-mono text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-600"
              />
              {campaignFilter && (
                <button
                  type="button"
                  onClick={() => setCampaignFilter("")}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300"
                >
                  <X className="w-3 h-3" />
                </button>
              )}
            </div>
            <select
              value={selectedCampaignId}
              disabled={!selectedAccountId || loadingCampaigns}
              onChange={(e) => handleCampaignSelect(e.target.value)}
              className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs font-mono text-zinc-100 focus:outline-none focus:border-zinc-600 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <option value="">
                {!selectedAccountId
                  ? "— Select an Ad Account first —"
                  : `— Select Meta ${entityLevel === "campaign" ? "Campaign" : entityLevel === "adset" ? "Ad Set" : "Ad"} —`}
              </option>
              {entityOptions.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name} ({item.id})
                </option>
              ))}
            </select>
          </div>

          {/* Step 2: Channel Selector */}
          <div className="space-y-1.5 flex flex-col justify-end">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-mono uppercase text-zinc-300">
                2. Telegram Channel
              </label>
              <span className="text-[10px] font-mono text-zinc-500">
                Channel-wide counts
              </span>
            </div>
            <select
              value={selectedChannelId}
              onChange={(e) => {
                setSelectedChannelId(e.target.value);
                hasCustomTitleRef.current = false;
              }}
              className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs font-mono text-zinc-100 focus:outline-none focus:border-zinc-600 cursor-pointer"
            >
              <option value="">— Select Target Channel —</option>
              {channels.map((ch) => (
                <option key={ch.id} value={ch.id}>
                  {ch.title} {ch.username ? `(@${ch.username})` : ""}
                </option>
              ))}
            </select>
            <div className="text-[10px] font-mono text-zinc-500">
              Calculates across all join requests on this channel without altering Meta links
            </div>
          </div>

          {/* Step 3: Date Range Picker */}
          <div className="space-y-1.5 flex flex-col justify-end">
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-mono uppercase text-zinc-300">
                3. Date Range
              </label>
              <span className="text-[10px] font-mono text-zinc-500">
                {dateRange?.start && dateRange?.end ? "Live IST Range" : "All-Time DB"}
              </span>
            </div>
            <DateRangePicker
              value={dateRange}
              onChange={(range) => {
                setDateRange(range as DateRangeValue | null);
                hasCustomTitleRef.current = false;
              }}
              placeholder="All-Time (or select dates)"
            />
            <div className="text-[10px] font-mono text-zinc-500">
              Select a range for live Meta + Telegram sync, or clear for All-Time totals
            </div>
          </div>
        </div>
      </div>

      {/* Live Dynamic Calculated Result Panel */}
      <div className="bg-zinc-900/30 border border-zinc-800 rounded p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-zinc-800">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-200 font-mono">
              Live Dynamic Calculated Result
            </h2>
            {evaluation && (
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-zinc-900 border border-zinc-700 text-[10px] font-mono text-zinc-200">
                {evaluation.is_live_data && (
                  <Radio className="w-2.5 h-2.5 text-zinc-100 animate-pulse" />
                )}
                <span>
                  {evaluation.is_live_data && evaluation.date_start && evaluation.date_end
                    ? `LIVE • ${evaluation.date_start} → ${evaluation.date_end}`
                    : "ALL-TIME DB"}
                </span>
              </span>
            )}
          </div>

          {evaluation && (
            <div className="text-[11px] font-mono text-zinc-400">
              Evaluated {formatIST(evaluation.evaluated_at)}
            </div>
          )}
        </div>

        {!selectedCampaignId || !selectedChannelId ? (
          <div className="py-10 text-center text-xs font-mono text-zinc-500">
            Select a Meta Campaign and a Telegram Channel above to compute live Spend, Meta CPR, Telegram Cost, Join Requests, and Conversion Rate.
          </div>
        ) : evaluating && !evaluation ? (
          <StatCardsSkeleton count={5} columnsClass="grid-cols-2 md:grid-cols-3 lg:grid-cols-5" />
        ) : evalError && !evaluation ? (
          <div className="py-10 text-center text-xs font-mono text-zinc-400">
            {evalError}
          </div>
        ) : evaluation ? (
          <>
            {/* Calculated KPI Preset Grid */}
            <div
              className={`grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3 font-mono transition-opacity ${
                evaluating ? "opacity-60" : "opacity-100"
              }`}
            >
              <div className="bg-zinc-950/70 border border-zinc-800 rounded p-3 space-y-1">
                <div className="text-[10px] uppercase text-zinc-500">Ad Spend</div>
                <div className="text-base font-bold text-zinc-100">
                  {formatCurrency(evaluation.total_spend, evaluation.currency)}
                </div>
                <div className="text-[10px] text-zinc-500">
                  CPC: {formatCurrency(evaluation.cpc, evaluation.currency)} • CPM:{" "}
                  {formatCurrency(evaluation.cpm, evaluation.currency)}
                </div>
              </div>

              <div className="bg-zinc-950/70 border border-zinc-800 rounded p-3 space-y-1">
                <div className="text-[10px] uppercase text-zinc-500">Clicks / Reach</div>
                <div className="text-base font-bold text-zinc-100">
                  {evaluation.total_clicks.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500">
                  {evaluation.total_reach > 0
                    ? `${evaluation.total_reach.toLocaleString()} reach`
                    : `${evaluation.total_impressions.toLocaleString()} impr.`}{" "}
                  • {evaluation.ctr_pct.toFixed(2)}% CTR
                </div>
              </div>

              <div className="bg-zinc-950/70 border border-zinc-800 rounded p-3 space-y-1">
                <div className="text-[10px] uppercase text-zinc-500">Results / Meta CPR</div>
                <div className="text-base font-bold text-zinc-100">
                  {evaluation.primary_results.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500 truncate" title={evaluation.primary_result_label}>
                  Meta CPR: {formatCurrency(evaluation.cost_per_result, evaluation.currency)} •{" "}
                  {evaluation.primary_result_label}
                </div>
              </div>

              <div className="bg-zinc-950 border border-zinc-600 rounded p-3 space-y-1">
                <div className="text-[10px] uppercase text-zinc-300 font-semibold">
                  Telegram Cost
                </div>
                <div className="text-base font-bold text-zinc-50">
                  {formatCurrency(evaluation.cost_per_join, evaluation.currency)}
                </div>
                <div className="text-[10px] text-zinc-400">
                  CPS: {formatCurrency(evaluation.cost_per_approved_member, evaluation.currency)} •{" "}
                  {evaluation.click_to_join_rate_pct.toFixed(1)}% Conv
                </div>
              </div>

              <div className="bg-zinc-950/70 border border-zinc-800 rounded p-3 space-y-1">
                <div className="text-[10px] uppercase text-zinc-500">Join Req. Funnel</div>
                <div className="text-base font-bold text-zinc-100">
                  {evaluation.total_join_requests.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500">
                  Approved: {evaluation.total_approved_members.toLocaleString()} • Pending:{" "}
                  {evaluation.total_pending_requests.toLocaleString()}
                </div>
              </div>
            </div>

            {/* Save Calculated Result Strip */}
            <div className="pt-4 border-t border-zinc-800/80 flex flex-col md:flex-row items-stretch md:items-end gap-3">
              <div className="flex-1 space-y-1">
                <label className="text-[10px] font-mono uppercase text-zinc-400">
                  Snapshot Label
                </label>
                <input
                  type="text"
                  value={snapshotTitle}
                  onChange={(e) => {
                    setSnapshotTitle(e.target.value);
                    hasCustomTitleRef.current = true;
                  }}
                  placeholder="Enter a name for this calculated result..."
                  className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600"
                />
              </div>

              <div className="flex-1 space-y-1">
                <label className="text-[10px] font-mono uppercase text-zinc-400">
                  Notes (Optional)
                </label>
                <input
                  type="text"
                  value={snapshotNotes}
                  onChange={(e) => setSnapshotNotes(e.target.value)}
                  placeholder="Optional observation or context..."
                  className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-600"
                />
              </div>

              <button
                type="button"
                onClick={handleSaveSnapshot}
                disabled={saving || evaluating}
                className="inline-flex items-center justify-center gap-2 px-4 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors disabled:opacity-50 shrink-0 h-[34px]"
              >
                <Save className="w-3.5 h-3.5" />
                <span>{saving ? "Saving..." : "Save Calculated Result"}</span>
              </button>
            </div>
          </>
        ) : null}
      </div>

      {/* Saved Results History Table (Paginated & Searchable) */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300 font-mono">
              Saved Calculation Snapshots
            </h2>
            <p className="text-[11px] text-zinc-500 font-mono mt-0.5">
              {snapTotal} saved calculations stored in database
            </p>
          </div>

          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="Search title, campaign, channel, notes..."
              value={snapSearch}
              onChange={(e) => {
                setSnapSearch(e.target.value);
                setSnapPage(1);
              }}
              className="bg-zinc-900 border border-zinc-800 rounded pl-8 pr-7 py-1.5 text-xs font-mono text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-600 w-64"
            />
            {snapSearch && (
              <button
                type="button"
                onClick={() => {
                  setSnapSearch("");
                  setSnapPage(1);
                }}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300"
                title="Clear search"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>

        <div className="bg-zinc-900/30 border border-zinc-800 rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-zinc-900/80 border-b border-zinc-800 text-zinc-400 text-[11px] uppercase">
                <tr>
                  <th className="py-2.5 px-3">Saved Snapshot</th>
                  <th className="py-2.5 px-3">Campaign</th>
                  <th className="py-2.5 px-3">Channel</th>
                  <th className="py-2.5 px-3">Date Scope</th>
                  <th className="py-2.5 px-3">Spend</th>
                  <th className="py-2.5 px-3">Meta CPR</th>
                  <th className="py-2.5 px-3">Telegram Cost</th>
                  <th className="py-2.5 px-3">Join Req.</th>
                  <th className="py-2.5 px-3">Conv. Rate</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60 text-zinc-300">
                {loadingSnapshots ? (
                  <TableSkeleton rows={5} columns={10} />
                ) : snapshots.length === 0 ? (
                  <tr>
                    <td colSpan={10} className="py-10 text-center text-zinc-500">
                      {snapSearch
                        ? `No snapshots match "${snapSearch}".`
                        : "No saved snapshots yet. Select controls above and click 'Save Calculated Result'."}
                    </td>
                  </tr>
                ) : (
                  snapshots.map((snap) => (
                    <tr key={snap.id} className="hover:bg-zinc-900/40 transition-colors">
                      <td className="py-2.5 px-3 font-sans">
                        <div className="font-medium text-zinc-100">{snap.title}</div>
                        <div className="text-[10px] font-mono text-zinc-500">
                          {formatIST(snap.created_at)}
                        </div>
                        {snap.notes && (
                          <div className="text-[11px] text-zinc-400 mt-0.5 max-w-[240px] truncate" title={snap.notes}>
                            {snap.notes}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="text-zinc-200 font-sans">{snap.campaign_name}</div>
                        <div className="text-[10px] text-zinc-500">{snap.campaign_id}</div>
                      </td>
                      <td className="py-2.5 px-3 font-sans text-zinc-200">
                        {snap.channel_title}
                      </td>
                      <td className="py-2.5 px-3 text-[11px] text-zinc-400">
                        {snap.date_start && snap.date_end
                          ? `${snap.date_start} → ${snap.date_end}`
                          : "All-Time (DB)"}
                      </td>
                      <td className="py-2.5 px-3 font-semibold text-zinc-100">
                        {formatCurrency(snap.total_spend, snap.currency)}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-zinc-100">
                          {formatCurrency(snap.cost_per_result, snap.currency)}
                        </div>
                        <div className="text-[10px] text-zinc-500 truncate max-w-[140px]" title={snap.primary_result_label}>
                          {snap.primary_results.toLocaleString()} {snap.primary_result_label}
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-zinc-100">
                          {formatCurrency(snap.cost_per_join, snap.currency)}
                        </div>
                        <div className="text-[10px] text-zinc-500">
                          CPS: {formatCurrency(snap.cost_per_approved_member, snap.currency)}
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-zinc-100">
                          {snap.total_join_requests.toLocaleString()}
                        </div>
                        <div className="text-[10px] text-zinc-500">
                          Appr: {snap.total_approved_members.toLocaleString()}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-zinc-300">
                        {snap.click_to_join_rate_pct.toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleLoadSnapshot(snap)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 text-[11px] transition-colors"
                            title="Load these controls into playground and re-evaluate live"
                          >
                            <RotateCcw className="w-3 h-3" />
                            <span>Load</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteSnapshot(snap.id)}
                            className="p-1.5 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-500 hover:text-zinc-200 border border-zinc-800 transition-colors"
                            title="Delete saved snapshot"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="border-t border-zinc-800">
            <TablePagination
              page={snapPage}
              pageSize={snapPageSize}
              total={snapTotal}
              totalPages={snapTotalPages}
              onPageChange={(newPage) => setSnapPage(newPage)}
              onPageSizeChange={(newSize) => {
                setSnapPageSize(newSize);
                setSnapPage(1);
              }}
              loading={loadingSnapshots}
            />
          </div>
        </div>
      </div>
    </div>
  );
};
