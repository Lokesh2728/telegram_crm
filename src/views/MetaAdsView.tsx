import React, { useEffect, useState, useCallback } from "react";
import {
  RefreshCw,
  Plus,
  Trash2,
  X,
  Search,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  SlidersHorizontal,
  Radio,
  Check,
  ChevronDown,
  ChevronUp,
  Layers,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi, patchApi, deleteApi } from "../lib/api";
import { formatCurrency } from "../lib/currency";
import { formatIST } from "../lib/dateUtils";
import { TablePagination } from "../components/common/TablePagination";
import { TableSkeleton, CardGridSkeleton } from "../components/common/Skeleton";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import type {
  MetaAdAccountItem,
  MetaAdItem,
  MetaAdSetItem,
  MetaCampaignItem,
  MetaAttributionReport,
  MetaAttributionSummary,
  MetaFullSyncResponse,
  MetaSyncStatusResponse,
} from "../types/api";

type CprMode = "auto" | "meta_event" | "telegram_metric" | "formula" | "manual";
type HierarchyLevel = "campaign" | "adset" | "ad";

interface MappingTarget {
  level: HierarchyLevel;
  id: string;
  name: string;
  currentChannelId?: number | null;
  currentInviteLink?: string | null;
  effectiveChannelTitle?: string | null;
  mappingSource?: string;
}

const SOURCE_BADGE_LABELS: Record<string, string> = {
  ad: "Via Ad",
  adset: "Via Ad Set",
  campaign: "Via Campaign",
};

export const MetaAdsView: React.FC = () => {
  const { channels, showToast } = useApp();
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);
  const [isConfigExpanded, setIsConfigExpanded] = useState(false);

  // Discovered Ad Accounts & Sync Status
  const [accounts, setAccounts] = useState<MetaAdAccountItem[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState<string>("");
  const [syncStatus, setSyncStatus] = useState<MetaSyncStatusResponse | null>(null);

  // Attribution table state
  const [reportLevel, setReportLevel] = useState<HierarchyLevel>("campaign");
  const [attributions, setAttributions] = useState<MetaAttributionReport[]>([]);
  const [attrSummary, setAttrSummary] = useState<MetaAttributionSummary | null>(null);

  // Directory hierarchy configuration state
  const [dirLevel, setDirLevel] = useState<HierarchyLevel>("campaign");
  const [dirLinkedOnly, setDirLinkedOnly] = useState(false);
  const [campaigns, setCampaigns] = useState<MetaCampaignItem[]>([]);
  const [adsets, setAdsets] = useState<MetaAdSetItem[]>([]);
  const [ads, setAds] = useState<MetaAdItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);

  // Attribution Report pagination, search & sort state (default 20, dynamic)
  const [attrPage, setAttrPage] = useState(1);
  const [attrPageSize, setAttrPageSize] = useState(20);
  const [attrTotal, setAttrTotal] = useState(0);
  const [attrTotalPages, setAttrTotalPages] = useState(1);
  const [attrSearch, setAttrSearch] = useState("");
  const [attrSortBy, setAttrSortBy] = useState("spend");
  const [attrSortOrder, setAttrSortOrder] = useState<"asc" | "desc">("desc");
  const [linkedOnly, setLinkedOnly] = useState(true);

  // Pagination state for hierarchy configuration directory (default 20, dynamic)
  const [campPage, setCampPage] = useState(1);
  const [campPageSize, setCampPageSize] = useState(20);
  const [campTotal, setCampTotal] = useState(0);
  const [campTotalPages, setCampTotalPages] = useState(1);

  // Unified Hierarchical Mapping state (Campaign / Ad Set / Ad)
  const [mappingTarget, setMappingTarget] = useState<MappingTarget | null>(null);
  const [selectedChannelForMap, setSelectedChannelForMap] = useState<number | "">("");
  const [inviteLinkForMap, setInviteLinkForMap] = useState("");
  const [savingMap, setSavingMap] = useState(false);

  // Create Campaign Modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [newCampName, setNewCampName] = useState("");
  const [newCampId, setNewCampId] = useState("");
  const [newCampSpend, setNewCampSpend] = useState<number>(100);
  const [newCampClicks, setNewCampClicks] = useState<number>(250);
  const [newCampImpressions, setNewCampImpressions] = useState<number>(5000);
  const [newCampChannelId, setNewCampChannelId] = useState<number | "">("");
  const [newCampInviteLink, setNewCampInviteLink] = useState("");
  const [creatingCamp, setCreatingCamp] = useState(false);

  // CPR & Result Builder Modal state
  const [cprTarget, setCprTarget] = useState<MetaAttributionReport | null>(null);
  const [cprMode, setCprMode] = useState<CprMode>("auto");
  const [cprEventName, setCprEventName] = useState<string>("");
  const [cprFormulaEvents, setCprFormulaEvents] = useState<string[]>([]);
  const [cprManualCount, setCprManualCount] = useState<string>("0");
  const [cprManualLabel, setCprManualLabel] = useState<string>("");
  const [savingCpr, setSavingCpr] = useState(false);

  const isDateFiltered = Boolean(dateRange?.start && dateRange?.end);

  const loadSyncMetadata = useCallback(async () => {
    try {
      const [accRes, statusRes] = await Promise.allSettled([
        fetchApi<any>("/meta/accounts?page=1&page_size=100"),
        fetchApi<MetaSyncStatusResponse>("/meta/sync/status?limit=5"),
      ]);
      if (accRes.status === "fulfilled") {
        const aItems = Array.isArray(accRes.value) ? accRes.value : accRes.value?.items || [];
        setAccounts(aItems);
      }
      if (statusRes.status === "fulfilled") {
        setSyncStatus(statusRes.value);
      }
    } catch {
      // Non-blocking metadata refresh
    }
  }, []);

  useEffect(() => {
    loadSyncMetadata();
  }, [loadSyncMetadata]);

  const loadData = useCallback(
    async (forceRefresh = false) => {
      setLoading(true);
      try {
        const accountParam = selectedAccountId
          ? `&ad_account_id=${encodeURIComponent(selectedAccountId)}`
          : "";
        const searchParam = attrSearch.trim() ? `&search=${encodeURIComponent(attrSearch.trim())}` : "";
        const dateParam =
          dateRange?.start && dateRange?.end
            ? `&start_date=${encodeURIComponent(dateRange.start)}&end_date=${encodeURIComponent(dateRange.end)}`
            : "";
        const refreshParam = forceRefresh ? "&refresh=true" : "";

        const dirEndpoint =
          dirLevel === "campaign"
            ? `/meta/campaigns?page=${campPage}&page_size=${campPageSize}${accountParam}${searchParam}${dateParam}${refreshParam}`
            : dirLevel === "adset"
            ? `/meta/adsets?page=${campPage}&page_size=${campPageSize}${accountParam}${searchParam}`
            : `/meta/ads?page=${campPage}&page_size=${campPageSize}${accountParam}${searchParam}`;

        const [attrRes, dirRes] = await Promise.allSettled([
          fetchApi<any>(
            `/meta/attribution/report?page=${attrPage}&page_size=${attrPageSize}&sort_by=${attrSortBy}&sort_order=${attrSortOrder}&linked_only=${linkedOnly}&level=${reportLevel}${accountParam}${searchParam}${dateParam}${refreshParam}`
          ),
          fetchApi<any>(dirEndpoint),
        ]);

        if (attrRes.status === "fulfilled") {
          const aData = attrRes.value;
          const items = Array.isArray(aData) ? aData : aData?.items || [];
          const totalCount = aData?.total ?? (aData?.pagination?.total ?? items.length);
          const pagesCount =
            aData?.total_pages ??
            (aData?.pagination?.total_pages ?? Math.max(1, Math.ceil(totalCount / attrPageSize)));
          setAttributions(items);
          setAttrSummary(aData?.summary || null);
          setAttrTotal(totalCount);
          setAttrTotalPages(pagesCount);
        } else {
          setAttributions([]);
          setAttrSummary(null);
          setAttrTotal(0);
          setAttrTotalPages(1);
          const errDetail =
            (attrRes.reason as any)?.response?.data?.message ||
            (attrRes.reason as any)?.message ||
            "Failed to load live Meta attribution data";
          showToast(errDetail, "error");
        }
        if (dirRes.status === "fulfilled") {
          const cData = dirRes.value;
          const items = Array.isArray(cData) ? cData : cData?.items || [];
          const totalCount = cData?.total ?? (cData?.pagination?.total ?? items.length);
          const pagesCount =
            cData?.total_pages ??
            (cData?.pagination?.total_pages ?? Math.max(1, Math.ceil(totalCount / campPageSize)));
          if (dirLevel === "campaign") {
            setCampaigns(items);
          } else if (dirLevel === "adset") {
            setAdsets(items);
          } else {
            setAds(items);
          }
          setCampTotal(totalCount);
          setCampTotalPages(pagesCount);
        }
      } catch (err: any) {
        showToast(err?.message || "Failed to load Meta ad data", "error");
      } finally {
        setLoading(false);
      }
    },
    [
      attrPage,
      attrPageSize,
      attrSearch,
      attrSortBy,
      attrSortOrder,
      linkedOnly,
      reportLevel,
      selectedAccountId,
      dateRange,
      dirLevel,
      campPage,
      campPageSize,
      showToast,
    ]
  );

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSort = (field: string) => {
    if (attrSortBy === field) {
      setAttrSortOrder((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setAttrSortBy(field);
      setAttrSortOrder("desc");
    }
    setAttrPage(1);
  };

  const renderSortIcon = (field: string) => {
    if (attrSortBy !== field) {
      return <ArrowUpDown className="w-3 h-3 text-zinc-600 inline ml-1 opacity-60" />;
    }
    return attrSortOrder === "asc" ? (
      <ArrowUp className="w-3 h-3 text-zinc-100 inline ml-1" />
    ) : (
      <ArrowDown className="w-3 h-3 text-zinc-100 inline ml-1" />
    );
  };

  const handleSyncMeta = async () => {
    setSyncing(true);
    try {
      const res = await postApi<MetaFullSyncResponse>("/meta/sync", {
        ad_account_id: selectedAccountId || null,
        date_preset: "maximum",
      });
      const summaryMsg = `Meta Sync (${res.status}): ${res.accounts_synced}/${res.accounts_discovered} accounts • ${res.campaigns_synced} campaigns, ${res.adsets_synced} ad sets, ${res.ads_synced} ads`;
      showToast(summaryMsg, res.errors_count > 0 ? "info" : "success");
      await Promise.all([loadSyncMetadata(), loadData(true)]);
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to sync Meta Graph hierarchy", "error");
      loadSyncMetadata();
    } finally {
      setSyncing(false);
    }
  };

  const handleCreateCampaign = async () => {
    if (!newCampName.trim() || !newCampId.trim()) {
      showToast("Please provide campaign name and campaign ID", "error");
      return;
    }

    setCreatingCamp(true);
    try {
      await postApi("/meta/campaigns", {
        name: newCampName.trim(),
        campaign_id: newCampId.trim(),
        ad_account_id: selectedAccountId || "act_default",
        spend: Number(newCampSpend) || 0,
        clicks: Number(newCampClicks) || 0,
        impressions: Number(newCampImpressions) || 0,
        associated_channel_id: newCampChannelId ? Number(newCampChannelId) : null,
        associated_invite_link: newCampInviteLink.trim() || null,
        status: "ACTIVE",
      });
      showToast(`Campaign '${newCampName}' created and linked successfully`, "success");
      setShowAddModal(false);
      setNewCampName("");
      setNewCampId("");
      await Promise.all([loadSyncMetadata(), loadData(true)]);
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to create campaign", "error");
    } finally {
      setCreatingCamp(false);
    }
  };

  const openMappingModal = (target: MappingTarget) => {
    setMappingTarget(target);
    setSelectedChannelForMap(target.currentChannelId || "");
    setInviteLinkForMap(target.currentInviteLink || "");
  };

  const handleSaveMapping = async () => {
    if (!mappingTarget) return;
    setSavingMap(true);
    try {
      const endpoint =
        mappingTarget.level === "campaign"
          ? `/meta/campaigns/${mappingTarget.id}/link`
          : mappingTarget.level === "adset"
          ? `/meta/adsets/${mappingTarget.id}/link`
          : `/meta/ads/${mappingTarget.id}/link`;

      await postApi(endpoint, {
        channel_id: selectedChannelForMap ? Number(selectedChannelForMap) : null,
        invite_link: inviteLinkForMap.trim() || null,
      });
      const label =
        mappingTarget.level === "campaign"
          ? "Campaign"
          : mappingTarget.level === "adset"
          ? "Ad Set"
          : "Ad";
      showToast(`${label} '${mappingTarget.name}' link updated successfully`, "success");
      setMappingTarget(null);
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to save channel link", "error");
    } finally {
      setSavingMap(false);
    }
  };

  const handleDeleteCampaign = async (campaignId: string) => {
    const confirmed = window.confirm("Are you sure you want to delete this tracked campaign?");
    if (!confirmed) return;

    try {
      await deleteApi(`/meta/campaigns/${campaignId}`);
      showToast("Campaign deleted", "success");
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to delete campaign", "error");
    }
  };

  const openCprBuilder = (report: MetaAttributionReport) => {
    setCprTarget(report);
    setCprMode((report.result_mode as CprMode) || "auto");
    setCprEventName(report.result_event_name || "");
    setCprFormulaEvents(report.result_formula_events || []);
    setCprManualCount(
      report.manual_results_count !== null && report.manual_results_count !== undefined
        ? String(report.manual_results_count)
        : String(report.primary_results || 0)
    );
    setCprManualLabel(report.manual_result_label || "");
  };

  const toggleFormulaEvent = (actionType: string) => {
    setCprFormulaEvents((prev) =>
      prev.includes(actionType) ? prev.filter((k) => k !== actionType) : [...prev, actionType]
    );
  };

  const previewCprStats = () => {
    if (!cprTarget) return { results: 0, cpr: 0 };
    const spend = cprTarget.total_spend || 0;
    const breakdown = cprTarget.events_breakdown || [];
    const map = new Map(breakdown.map((e) => [e.action_type, e]));
    let results = 0;
    if (cprMode === "manual") {
      results = Math.max(0, parseInt(cprManualCount || "0", 10) || 0);
    } else if (cprMode === "formula") {
      results = cprFormulaEvents.reduce((sum, key) => sum + (map.get(key)?.value || 0), 0);
    } else if (cprMode === "meta_event" || cprMode === "telegram_metric") {
      const m = map.get(cprEventName);
      if (m) {
        return {
          results: m.value,
          cpr: m.cost_per_action > 0 ? m.cost_per_action : m.value > 0 ? spend / m.value : 0,
        };
      }
    } else {
      return { results: cprTarget.primary_results ?? 0, cpr: cprTarget.cost_per_result ?? 0 };
    }
    return { results, cpr: results > 0 ? spend / results : 0 };
  };

  const handleSaveCprRule = async () => {
    if (!cprTarget) return;
    setSavingCpr(true);
    try {
      await patchApi(`/meta/campaigns/${cprTarget.campaign_id}/cpr-rule`, {
        result_mode: cprMode,
        result_event_name:
          cprMode === "meta_event" || cprMode === "telegram_metric" ? cprEventName || null : null,
        result_formula_events: cprMode === "formula" ? cprFormulaEvents : [],
        manual_results_count:
          cprMode === "manual" ? Math.max(0, parseInt(cprManualCount || "0", 10) || 0) : null,
        manual_result_label: cprManualLabel.trim() || null,
      });
      showToast(`Updated Result & CPR rule for ${cprTarget.campaign_name}`, "success");
      setCprTarget(null);
      loadData();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to save CPR rule", "error");
    } finally {
      setSavingCpr(false);
    }
  };

  const displayedAttributions = linkedOnly
    ? attributions.filter((r) => Boolean(r.channel_title && r.channel_id))
    : attributions;
  const liveBadgeVisible = attributions.some((r) => r.is_live_data) || isDateFiltered;

  return (
    <div className="flex-1 min-h-0 flex flex-col">
      <div className="flex-1 min-h-0 overflow-y-auto p-6">
        <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Meta Ads Attribution Engine
          </h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Multi-account hierarchy sync (Account → Campaign → Ad Set → Ad) & priority mapping (Ad → Ad Set → Campaign)
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Campaign</span>
          </button>
          <button
            onClick={handleSyncMeta}
            disabled={syncing}
            className="flex items-center gap-2 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
            <span>{syncing ? "Syncing Hierarchy..." : "Sync Meta Graph API"}</span>
          </button>
        </div>
      </div>

      {/* Discovered Ad Accounts & Sync Status Strip */}
      <div className="bg-zinc-900/40 border border-zinc-800 rounded px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3 text-[11px] font-mono">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5 text-zinc-400">
            <Layers className="w-3.5 h-3.5 text-zinc-400" />
            <span>Ad Account:</span>
          </div>
          <select
            value={selectedAccountId}
            onChange={(e) => {
              setSelectedAccountId(e.target.value);
              setAttrPage(1);
              setCampPage(1);
            }}
            className="bg-zinc-950 border border-zinc-800 text-zinc-200 rounded px-2.5 py-1 text-[11px] focus:outline-none focus:border-zinc-600 cursor-pointer"
          >
            <option value="">All Accessible Accounts ({accounts.length})</option>
            {accounts.map((acc) => (
              <option key={acc.account_id} value={acc.account_id}>
                {acc.name} ({acc.account_id} • {acc.currency})
              </option>
            ))}
          </select>

          {syncStatus && (
            <span className="text-zinc-500">
              {syncStatus.total_accounts} accts • {syncStatus.total_campaigns} camps •{" "}
              {syncStatus.total_adsets} adsets • {syncStatus.total_ads} ads
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 text-zinc-400">
          {syncStatus?.latest_sync ? (
            <>
              <span
                className={`px-1.5 py-0.5 rounded border text-[10px] uppercase ${
                  syncStatus.latest_sync.status === "completed"
                    ? "bg-zinc-900 border-zinc-700 text-zinc-200"
                    : syncStatus.latest_sync.status === "failed"
                    ? "bg-zinc-950 border-zinc-700 text-zinc-400"
                    : "bg-zinc-900 border-zinc-700 text-zinc-300"
                }`}
                title={syncStatus.latest_sync.error_summary || "Last hierarchy sync status"}
              >
                {syncStatus.latest_sync.status}
              </span>
              <span className="text-zinc-500">
                Last Sync:{" "}
                {formatIST(
                  syncStatus.latest_sync.completed_at || syncStatus.latest_sync.started_at,
                  false
                )}
              </span>
            </>
          ) : (
            <span className="text-zinc-500">No hierarchy sync recorded yet</span>
          )}
        </div>
      </div>

      {/* Attribution Performance Table */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300 font-mono">
                Attribution, Results & Meta CPR Report
              </h2>
              {liveBadgeVisible && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-zinc-900 border border-zinc-700 text-[10px] font-mono text-zinc-200">
                  <Radio className="w-2.5 h-2.5 text-zinc-100 animate-pulse" />
                  <span>
                    LIVE META API
                    {dateRange?.start && dateRange?.end
                      ? ` • ${dateRange.start} → ${dateRange.end}`
                      : ""}
                  </span>
                </span>
              )}
            </div>
            <p className="text-[11px] text-zinc-500 font-mono mt-0.5">
              {attrTotal} {reportLevel} attribution reports • sorted by {attrSortBy} ({attrSortOrder.toUpperCase()})
            </p>
          </div>

          {/* Search, Level, Date Range & Sort Filters */}
          <div className="flex flex-wrap items-center gap-2">
            {/* Hierarchy Attribution Level Switcher */}
            <div className="inline-flex rounded border border-zinc-800 bg-zinc-900 p-0.5 text-[11px] font-mono">
              {(["campaign", "adset", "ad"] as HierarchyLevel[]).map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => {
                    setReportLevel(lvl);
                    setAttrPage(1);
                  }}
                  className={`px-2 py-1 rounded transition-colors ${
                    reportLevel === lvl
                      ? "bg-zinc-100 text-zinc-950 font-semibold"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  {lvl === "campaign" ? "Campaigns" : lvl === "adset" ? "Ad Sets" : "Ads"}
                </button>
              ))}
            </div>

            {/* Local Date Range Picker */}
            <div className="w-56 sm:w-64">
              <DateRangePicker
                value={dateRange}
                onChange={(range) => {
                  setDateRange(range as DateRangeValue | null);
                  setAttrPage(1);
                  setCampPage(1);
                }}
                placeholder="Filter by date range (Live)"
              />
            </div>

            {isDateFiltered && (
              <button
                onClick={() => loadData(true)}
                disabled={loading}
                className="p-1.5 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 transition-colors"
                title="Force refresh live Meta Graph data"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              </button>
            )}

            {/* Search Input */}
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-500" />
              <input
                type="text"
                placeholder="Search name, ID, channel..."
                value={attrSearch}
                onChange={(e) => {
                  setAttrSearch(e.target.value);
                  setAttrPage(1);
                  setCampPage(1);
                }}
                className="bg-zinc-900 border border-zinc-800 rounded pl-8 pr-7 py-1.5 text-xs font-mono text-zinc-200 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-600 w-52 sm:w-60"
              />
              {attrSearch && (
                <button
                  onClick={() => {
                    setAttrSearch("");
                    setAttrPage(1);
                    setCampPage(1);
                  }}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300"
                  title="Clear search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            {/* Linked vs All Campaigns Segmented Toggle */}
            <div className="inline-flex rounded border border-zinc-800 bg-zinc-900 p-0.5 text-xs font-mono">
              <button
                type="button"
                onClick={() => {
                  setLinkedOnly(true);
                  setAttrPage(1);
                }}
                className={`px-2.5 py-1 rounded transition-colors ${
                  linkedOnly
                    ? "bg-zinc-100 text-zinc-950 font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Linked
              </button>
              <button
                type="button"
                onClick={() => {
                  setLinkedOnly(false);
                  setAttrPage(1);
                }}
                className={`px-2.5 py-1 rounded transition-colors ${
                  !linkedOnly
                    ? "bg-zinc-100 text-zinc-950 font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                All Campaigns
              </button>
            </div>

            {/* Sort Dropdown Filter */}
            <div className="flex items-center gap-1.5 bg-zinc-900 border border-zinc-800 rounded px-2.5 py-1.5 text-xs font-mono text-zinc-300">
              <ArrowUpDown className="w-3.5 h-3.5 text-zinc-500" />
              <span className="text-zinc-500 text-[11px]">Sort:</span>
              <select
                value={`${attrSortBy}:${attrSortOrder}`}
                onChange={(e) => {
                  const [by, order] = e.target.value.split(":") as [string, "asc" | "desc"];
                  setAttrSortBy(by);
                  setAttrSortOrder(order);
                  setAttrPage(1);
                }}
                className="bg-transparent text-zinc-200 text-xs focus:outline-none cursor-pointer"
              >
                <option value="spend:desc" className="bg-zinc-900">Spend (High to Low)</option>
                <option value="spend:asc" className="bg-zinc-900">Spend (Low to High)</option>
                <option value="results:desc" className="bg-zinc-900">Results (Most)</option>
                <option value="cpr:asc" className="bg-zinc-900">Meta CPR (Lowest First)</option>
                <option value="cpr:desc" className="bg-zinc-900">Meta CPR (Highest First)</option>
                <option value="cpj:asc" className="bg-zinc-900">Telegram Cost (Lowest First / Best ROI)</option>
                <option value="cpj:desc" className="bg-zinc-900">Telegram Cost (Highest First)</option>
                <option value="cps:asc" className="bg-zinc-900">Approved Cost / CPS (Lowest First)</option>
                <option value="cps:desc" className="bg-zinc-900">Approved Cost / CPS (Highest First)</option>
                <option value="join_requests:desc" className="bg-zinc-900">Join Requests (Most)</option>
                <option value="approved:desc" className="bg-zinc-900">Approved Members (Most)</option>
                <option value="clicks:desc" className="bg-zinc-900">Clicks (Most)</option>
                <option value="conv_rate:desc" className="bg-zinc-900">Conv. Rate (High to Low)</option>
                <option value="name:asc" className="bg-zinc-900">Campaign Name (A to Z)</option>
                <option value="name:desc" className="bg-zinc-900">Campaign Name (Z to A)</option>
              </select>
            </div>
          </div>
        </div>

        <div className="bg-zinc-900/30 border border-zinc-800 rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-zinc-900/80 border-b border-zinc-800 text-zinc-400 text-[11px] uppercase">
                <tr>
                  <th
                    onClick={() => handleSort("name")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "name" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>
                      {reportLevel === "campaign"
                        ? "Campaign"
                        : reportLevel === "adset"
                        ? "Ad Set"
                        : "Ad"}
                    </span>
                    {renderSortIcon("name")}
                  </th>
                  <th
                    onClick={() => handleSort("channel")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "channel" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Mapped Channel</span>
                    {renderSortIcon("channel")}
                  </th>
                  <th
                    onClick={() => handleSort("spend")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "spend" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Spend</span>
                    {renderSortIcon("spend")}
                  </th>
                  <th
                    onClick={() => handleSort("clicks")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "clicks" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Clicks / Reach</span>
                    {renderSortIcon("clicks")}
                  </th>
                  <th
                    onClick={() => handleSort("results")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "results" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Results</span>
                    {renderSortIcon("results")}
                  </th>
                  <th
                    onClick={() => handleSort("cpr")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "cpr" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Meta CPR</span>
                    {renderSortIcon("cpr")}
                  </th>
                  <th
                    onClick={() => handleSort("cpj")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "cpj" ? "text-zinc-100 font-semibold" : ""}`}
                    title="Telegram Cost = Spend ÷ Total Join Requests (CPS = Spend ÷ Approved Members)"
                  >
                    <span>Telegram Cost</span>
                    {renderSortIcon("cpj")}
                  </th>
                  <th
                    onClick={() => handleSort("join_requests")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "join_requests" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Join Req.</span>
                    {renderSortIcon("join_requests")}
                  </th>
                  <th
                    onClick={() => handleSort("approved")}
                    className={`py-2.5 px-3 cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "approved" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Approved</span>
                    {renderSortIcon("approved")}
                  </th>
                  <th
                    onClick={() => handleSort("conv_rate")}
                    className={`py-2.5 px-3 text-right cursor-pointer select-none hover:text-zinc-200 transition-colors ${attrSortBy === "conv_rate" ? "text-zinc-100 font-semibold" : ""}`}
                  >
                    <span>Conv. Rate</span>
                    {renderSortIcon("conv_rate")}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/60 text-zinc-300">
                {loading ? (
                  <TableSkeleton rows={6} columns={10} />
                ) : displayedAttributions.length === 0 ? (
                  <tr>
                    <td colSpan={10} className="py-12 text-center text-zinc-400">
                      {attrSearch
                        ? `No attribution reports found matching "${attrSearch}".`
                        : linkedOnly
                        ? `No mapped channels at ${reportLevel} level on this page. Map a Campaign / Ad Set / Ad below or switch to 'All Campaigns'.`
                        : "No attribution data found. Run Sync Meta Graph API to pull accessible accounts, campaigns, ad sets, and ads."}
                    </td>
                  </tr>
                ) : (
                  displayedAttributions.map((row) => {
                    const rowId = row.entity_id || row.campaign_id;
                    const rowName = row.entity_name || row.campaign_name;
                    const mapSrc = row.mapping_source || "unmapped";
                    return (
                    <tr key={`${reportLevel}:${rowId}`} className="hover:bg-zinc-900/40 transition-colors">
                      <td className="py-2.5 px-3 font-sans">
                        <div className="font-medium text-zinc-100">{rowName}</div>
                        <div className="text-[11px] font-mono text-zinc-500">
                          {rowId}
                        </div>
                        {reportLevel === "adset" && (
                          <div className="text-[10px] font-mono text-zinc-500 truncate max-w-[220px]">
                            Campaign: {row.campaign_name}
                          </div>
                        )}
                        {reportLevel === "ad" && (
                          <div className="text-[10px] font-mono text-zinc-500 truncate max-w-[240px]">
                            {row.campaign_name} › {row.adset_name || row.adset_id}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-zinc-400">
                        {row.channel_title ? (
                          <div className="space-y-0.5">
                            <span className="text-zinc-200 font-sans block">{row.channel_title}</span>
                            {SOURCE_BADGE_LABELS[mapSrc] && (
                              <span
                                className="inline-block text-[9px] font-mono px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-700 text-zinc-300"
                                title="Effective channel resolved using priority: Ad -> Ad Set -> Campaign"
                              >
                                {SOURCE_BADGE_LABELS[mapSrc]}
                              </span>
                            )}
                          </div>
                        ) : (
                          <div>
                            <span className="text-zinc-500 italic">Unmapped</span>
                            {reportLevel === "campaign" && (row.child_mapped_count || 0) > 0 && (
                              <div className="text-[10px] font-mono text-zinc-400">
                                {row.child_mapped_count} child overrides
                              </div>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-semibold text-zinc-100">
                        {formatCurrency(row.total_spend ?? 0, row.currency)}
                      </td>
                      <td className="py-2.5 px-3 text-zinc-300">
                        <div>{(row.total_clicks ?? 0).toLocaleString()} clicks</div>
                        <div className="text-[10px] text-zinc-500">
                          {(row.total_reach ?? 0) > 0
                            ? `${(row.total_reach ?? 0).toLocaleString()} reach • ${(row.ctr_pct ?? 0).toFixed(2)}% CTR`
                            : `${(row.total_impressions ?? 0).toLocaleString()} impr.`}
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <button
                          onClick={() => openCprBuilder(row)}
                          className="text-left group hover:bg-zinc-800/80 px-2 py-1 -mx-2 rounded transition-colors"
                          title="Click to inspect Meta actions or build custom Result & CPR"
                        >
                          <div className="font-semibold text-zinc-100 flex items-center gap-1.5">
                            <span>{(row.primary_results ?? 0).toLocaleString()}</span>
                            <SlidersHorizontal className="w-3 h-3 text-zinc-500 group-hover:text-zinc-200" />
                          </div>
                          <div className="text-[10px] text-zinc-400 truncate max-w-[140px]">
                            {row.result_mode === "manual" ? "Manual: " : ""}
                            {row.primary_result_label || "Results"}
                          </div>
                        </button>
                      </td>
                      <td className="py-2.5 px-3">
                        <button
                          onClick={() => openCprBuilder(row)}
                          className="font-semibold text-zinc-100 hover:underline text-left"
                          title="Configure CPR calculation"
                        >
                          {formatCurrency(row.cost_per_result ?? 0, row.currency)}
                        </button>
                      </td>
                      <td
                        className="py-2.5 px-3"
                        title="Telegram Cost = Spend ÷ Total Join Requests (CPS = Spend ÷ Approved Members)"
                      >
                        <div className="font-semibold text-zinc-100">
                          {formatCurrency(row.cost_per_join ?? 0, row.currency)}
                        </div>
                        <div className="text-[10px] text-zinc-500">
                          CPS: {formatCurrency(row.cost_per_approved_member ?? 0, row.currency)}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-zinc-200 font-semibold">
                        {row.total_join_requests ?? 0}
                      </td>
                      <td className="py-2.5 px-3 text-zinc-300">
                        {row.total_approved_members ?? 0}
                      </td>
                      <td className="py-2.5 px-3 text-right text-zinc-400">
                        {(row.click_to_join_rate_pct ?? 0).toFixed(1)}%
                      </td>
                    </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Dynamic Pagination Bar (Rows per page in bottom left corner) */}
          <div className="border-t border-zinc-800">
            <TablePagination
              page={attrPage}
              pageSize={attrPageSize}
              total={attrTotal}
              totalPages={attrTotalPages}
              onPageChange={(newPage) => setAttrPage(newPage)}
              onPageSizeChange={(newSize) => {
                setAttrPageSize(newSize);
                setAttrPage(1);
              }}
              loading={loading}
            />
          </div>
        </div>
      </div>

      {/* Hierarchical Channel Link Configuration (Campaign -> Ad Set -> Ad) */}
      <div className="space-y-3 pt-4 border-t border-zinc-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300 font-mono">
              Hierarchy to Channel Link Configuration
            </h2>
            <div className="inline-flex rounded border border-zinc-800 bg-zinc-900 p-0.5 text-[11px] font-mono">
              {(["campaign", "adset", "ad"] as HierarchyLevel[]).map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => {
                    setDirLevel(lvl);
                    setCampPage(1);
                    if (!isConfigExpanded) setIsConfigExpanded(true);
                  }}
                  className={`px-2 py-0.5 rounded transition-colors ${
                    dirLevel === lvl
                      ? "bg-zinc-100 text-zinc-950 font-semibold"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  {lvl === "campaign" ? "Campaigns" : lvl === "adset" ? "Ad Sets" : "Ads"}
                </button>
              ))}
            </div>
            <div className="inline-flex rounded border border-zinc-800 bg-zinc-900 p-0.5 text-[11px] font-mono">
              <button
                type="button"
                onClick={() => setDirLinkedOnly(false)}
                className={`px-2 py-0.5 rounded transition-colors ${
                  !dirLinkedOnly
                    ? "bg-zinc-100 text-zinc-950 font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                All
              </button>
              <button
                type="button"
                onClick={() => setDirLinkedOnly(true)}
                className={`px-2 py-0.5 rounded transition-colors ${
                  dirLinkedOnly
                    ? "bg-zinc-100 text-zinc-950 font-semibold"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Linked
              </button>
            </div>
            <span className="text-[10px] font-mono text-zinc-500 hidden sm:inline">
              Priority: Ad → Ad Set → Campaign
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="text-[11px] text-zinc-500 font-mono">
              {campTotal} {dirLevel === "campaign" ? "campaigns" : dirLevel === "adset" ? "ad sets" : "ads"} tracked
            </span>
            <button
              type="button"
              onClick={() => setIsConfigExpanded((prev) => !prev)}
              className="inline-flex items-center gap-1 px-2 py-1 text-[11px] font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors"
              title={isConfigExpanded ? "Collapse link configuration" : "Expand link configuration"}
              aria-expanded={isConfigExpanded}
            >
              {isConfigExpanded ? (
                <>
                  <ChevronUp className="w-3.5 h-3.5" />
                  <span>Collapse</span>
                </>
              ) : (
                <>
                  <ChevronDown className="w-3.5 h-3.5" />
                  <span>Expand</span>
                </>
              )}
            </button>
          </div>
        </div>

        {isConfigExpanded && (() => {
          const cards =
            dirLevel === "campaign"
              ? campaigns.map((c) => ({
                  id: c.campaign_id,
                  name: c.name,
                  status: c.status,
                  subtitle: `Campaign ID: ${c.campaign_id} • ${c.adsets_count || 0} ad sets • ${c.ads_count || 0} ads`,
                  parentText: `Account: ${c.ad_account_id}`,
                  spend: c.spend,
                  currency: c.currency,
                  clicks: c.clicks,
                  impressions: c.impressions,
                  reach: c.reach || 0,
                  directChannelId: c.associated_channel_id,
                  directChannelTitle: c.associated_channel_title,
                  directInviteLink: c.associated_invite_link,
                  effectiveChannelId: c.associated_channel_id,
                  effectiveChannelTitle: c.associated_channel_title,
                  effectiveInviteLink: c.associated_invite_link,
                  mappingSource: c.associated_channel_id ? "campaign" : "unmapped",
                  childMappedCount: c.child_mapped_count || 0,
                  matchedAttr: attributions.find((a) => a.campaign_id === c.campaign_id),
                }))
              : dirLevel === "adset"
              ? adsets.map((s) => ({
                  id: s.adset_id,
                  name: s.name,
                  status: s.status,
                  subtitle: `Ad Set ID: ${s.adset_id} • ${s.ads_count || 0} ads`,
                  parentText: `Campaign: ${s.campaign_name || s.campaign_id}`,
                  spend: s.spend,
                  currency: s.currency,
                  clicks: s.clicks,
                  impressions: s.impressions,
                  reach: s.reach || 0,
                  directChannelId: s.associated_channel_id,
                  directChannelTitle: s.associated_channel_title,
                  directInviteLink: s.associated_invite_link,
                  effectiveChannelId: s.effective_channel_id,
                  effectiveChannelTitle: s.effective_channel_title,
                  effectiveInviteLink: s.effective_invite_link,
                  mappingSource: s.mapping_source,
                  childMappedCount: 0,
                  matchedAttr: undefined,
                }))
              : ads.map((a) => ({
                  id: a.ad_id,
                  name: a.name,
                  status: a.status,
                  subtitle: `Ad ID: ${a.ad_id}`,
                  parentText: `${a.campaign_name || a.campaign_id} › ${a.adset_name || a.adset_id}`,
                  spend: a.spend,
                  currency: a.currency,
                  clicks: a.clicks,
                  impressions: a.impressions,
                  reach: a.reach || 0,
                  directChannelId: a.associated_channel_id,
                  directChannelTitle: a.associated_channel_title,
                  directInviteLink: a.associated_invite_link,
                  effectiveChannelId: a.effective_channel_id,
                  effectiveChannelTitle: a.effective_channel_title,
                  effectiveInviteLink: a.effective_invite_link,
                  mappingSource: a.mapping_source,
                  childMappedCount: 0,
                  matchedAttr: undefined,
                }));

          const visibleCards = dirLinkedOnly
            ? cards.filter((item) => Boolean(item.effectiveChannelId))
            : cards;

          return (
          <>
            {loading ? (
              <CardGridSkeleton count={6} />
            ) : visibleCards.length === 0 ? (
              <div className="text-xs font-mono text-zinc-500 py-6 text-center border border-zinc-800/80 rounded bg-zinc-900/20">
                No {dirLevel === "campaign" ? "campaigns" : dirLevel === "adset" ? "ad sets" : "ads"} found matching your current filter.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {visibleCards.map((item) => (
                  <div
                    key={`${dirLevel}:${item.id}`}
                    className="bg-zinc-900/40 border border-zinc-800 rounded p-4 space-y-3 hover:border-zinc-700 transition-colors flex flex-col justify-between"
                  >
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h4 className="text-xs font-semibold text-zinc-200 truncate" title={item.name}>
                            {item.name}
                          </h4>
                          <div className="text-[10px] font-mono text-zinc-400">
                            {item.subtitle} • {item.status}
                          </div>
                          <div className="text-[10px] font-mono text-zinc-500 truncate" title={item.parentText}>
                            {item.parentText}
                          </div>
                        </div>
                        <span className="text-xs font-mono text-zinc-200 font-semibold shrink-0">
                          {formatCurrency(item.spend, item.currency)}
                        </span>
                      </div>

                      <div className="text-[11px] font-mono text-zinc-400 space-y-1">
                        <div>
                          Clicks: {item.clicks} • Impr: {item.impressions.toLocaleString()}
                          {item.reach ? ` • Reach: ${item.reach.toLocaleString()}` : ""}
                        </div>
                        <div>
                          Effective Channel:{" "}
                          {item.effectiveChannelId ? (
                            <span className="text-zinc-200 font-semibold">
                              {item.effectiveChannelTitle || `Channel #${item.effectiveChannelId}`}
                              {SOURCE_BADGE_LABELS[item.mappingSource] && (
                                <span className="ml-1.5 text-[9px] px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-700 text-zinc-300 font-normal">
                                  {item.directChannelId ? "Direct" : `Inherited (${SOURCE_BADGE_LABELS[item.mappingSource]})`}
                                </span>
                              )}
                            </span>
                          ) : (
                            <span className="text-zinc-500 italic">Not Linked</span>
                          )}
                        </div>
                        {dirLevel === "campaign" && item.childMappedCount > 0 && (
                          <div className="text-[10px] text-zinc-400">
                            Child Overrides: {item.childMappedCount} mapped Ad Sets / Ads
                          </div>
                        )}
                        <div>
                          Invite Link:{" "}
                          {item.effectiveInviteLink ? (
                            <span className="text-zinc-300 underline break-all">
                              {item.effectiveInviteLink}
                            </span>
                          ) : (
                            <span className="text-zinc-500 italic">None</span>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 pt-2 border-t border-zinc-800/80">
                      <button
                        onClick={() =>
                          openMappingModal({
                            level: dirLevel,
                            id: item.id,
                            name: item.name,
                            currentChannelId: item.directChannelId,
                            currentInviteLink: item.directInviteLink,
                            effectiveChannelTitle: item.effectiveChannelTitle,
                            mappingSource: item.mappingSource,
                          })
                        }
                        className="flex-1 py-1 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-mono rounded transition-colors text-center"
                      >
                        {item.directChannelId ? "Edit Direct Link" : "Configure Link"}
                      </button>
                      {dirLevel === "campaign" && item.matchedAttr && (
                        <button
                          onClick={() => openCprBuilder(item.matchedAttr!)}
                          className="px-2.5 py-1 bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-700 text-xs font-mono rounded transition-colors"
                          title="Build or customize Results & CPR"
                        >
                          Build CPR
                        </button>
                      )}
                      {dirLevel === "campaign" && (
                        <button
                          onClick={() => handleDeleteCampaign(item.id)}
                          className="p-1 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-500 hover:text-zinc-200 border border-zinc-800"
                          title="Delete Campaign"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Dynamic Pagination Bar (Rows per page in bottom left corner) */}
            <div className="rounded border border-zinc-800 overflow-hidden">
              <TablePagination
                page={campPage}
                pageSize={campPageSize}
                total={campTotal}
                totalPages={campTotalPages}
                onPageChange={(newPage) => setCampPage(newPage)}
                onPageSizeChange={(newSize) => {
                  setCampPageSize(newSize);
                  setCampPage(1);
                }}
                loading={loading}
              />
            </div>
          </>
          );
        })()}
      </div>
        </div>
      </div>

      {/* Fixed Overall Costings Summary Bar (visible immediately at bottom when All Campaigns is selected) */}
      {!linkedOnly && attrSummary && (
        <div className="shrink-0 z-20 border-t border-zinc-800 bg-zinc-950/95 backdrop-blur px-6 py-3 font-mono shadow-2xl">
          <div className="max-w-7xl mx-auto space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-zinc-800/80">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
                  Overall Costings Summary
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-zinc-300">
                  {attrSummary.total_campaigns} {reportLevel}s
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-[10px] text-zinc-400">
                <span className="px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800">
                  Filter: All Campaigns
                </span>
                <span className="px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800">
                  {isDateFiltered && dateRange?.start && dateRange?.end
                    ? `${dateRange.start} → ${dateRange.end} (Live)`
                    : "All-Time (DB)"}
                </span>
                {attrSearch.trim() && (
                  <span className="px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-zinc-200">
                    Search: "{attrSearch.trim()}"
                  </span>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
              <div className="bg-zinc-900/70 border border-zinc-800/80 rounded p-2 space-y-0.5">
                <div className="text-[10px] uppercase text-zinc-500">Total Spend</div>
                <div className="text-sm font-bold text-zinc-100">
                  {formatCurrency(attrSummary.total_spend, attrSummary.currency)}
                </div>
                <div className="text-[10px] text-zinc-500">
                  CPM: {formatCurrency(attrSummary.overall_cpm, attrSummary.currency)}
                </div>
              </div>

              <div className="bg-zinc-900/70 border border-zinc-800/80 rounded p-2 space-y-0.5">
                <div className="text-[10px] uppercase text-zinc-500">Impressions / Reach</div>
                <div className="text-sm font-bold text-zinc-100">
                  {attrSummary.total_impressions.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500">
                  Reach: {attrSummary.total_reach.toLocaleString()}
                </div>
              </div>

              <div className="bg-zinc-900/70 border border-zinc-800/80 rounded p-2 space-y-0.5">
                <div className="text-[10px] uppercase text-zinc-500">Clicks / CPC</div>
                <div className="text-sm font-bold text-zinc-100">
                  {attrSummary.total_clicks.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500">
                  CPC: {formatCurrency(attrSummary.overall_cpc, attrSummary.currency)} •{" "}
                  {attrSummary.overall_ctr_pct.toFixed(2)}% CTR
                </div>
              </div>

              <div className="bg-zinc-900/70 border border-zinc-800/80 rounded p-2 space-y-0.5">
                <div className="text-[10px] uppercase text-zinc-500">Total Results / Meta CPR</div>
                <div className="text-sm font-bold text-zinc-100">
                  {attrSummary.total_results.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500">
                  Overall Meta CPR: {formatCurrency(attrSummary.overall_cpr, attrSummary.currency)}
                </div>
              </div>

              <div className="bg-zinc-900/70 border border-zinc-800/80 rounded p-2 space-y-0.5">
                <div className="text-[10px] uppercase text-zinc-500">Overall Telegram Cost</div>
                <div className="text-sm font-bold text-zinc-100">
                  {formatCurrency(attrSummary.overall_cpj, attrSummary.currency)}
                </div>
                <div className="text-[10px] text-zinc-500">
                  CPS: {formatCurrency(attrSummary.overall_cps, attrSummary.currency)} •{" "}
                  {attrSummary.overall_conv_rate_pct.toFixed(1)}% Conv
                </div>
              </div>

              <div className="bg-zinc-900/70 border border-zinc-800/80 rounded p-2 space-y-0.5">
                <div className="text-[10px] uppercase text-zinc-500">Join Req. / Approved</div>
                <div className="text-sm font-bold text-zinc-100">
                  {attrSummary.total_join_requests.toLocaleString()}
                </div>
                <div className="text-[10px] text-zinc-500">
                  Approved: {attrSummary.total_approved_members.toLocaleString()}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* CPR & Result Builder Modal */}
      {cprTarget && (
        <div className="fixed inset-0 bg-zinc-950/85 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-2xl w-full max-h-[90vh] flex flex-col shadow-2xl">
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-zinc-800">
              <div>
                <h3 className="text-sm font-semibold text-zinc-100">
                  Results & Cost Per Result (CPR) Builder
                </h3>
                <p className="text-[11px] font-mono text-zinc-400">
                  {cprTarget.campaign_name} ({cprTarget.campaign_id})
                </p>
              </div>
              <button
                onClick={() => setCprTarget(null)}
                className="text-zinc-400 hover:text-zinc-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 space-y-4 overflow-y-auto text-xs font-mono">
              {/* Live Summary Strip */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 bg-zinc-950 border border-zinc-800 rounded p-3">
                <div>
                  <div className="text-[10px] text-zinc-500">SPEND</div>
                  <div className="text-sm font-semibold text-zinc-100">
                    {formatCurrency(cprTarget.total_spend, cprTarget.currency)}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-zinc-500">REACH / IMPR</div>
                  <div className="text-sm font-semibold text-zinc-200">
                    {(cprTarget.total_reach ?? 0).toLocaleString()} / {(cprTarget.total_impressions ?? 0).toLocaleString()}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-zinc-500">PREVIEW RESULTS</div>
                  <div className="text-sm font-semibold text-zinc-100">
                    {previewCprStats().results.toLocaleString()}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-zinc-500">PREVIEW CPR</div>
                  <div className="text-sm font-semibold text-zinc-100">
                    {formatCurrency(previewCprStats().cpr, cprTarget.currency)}
                  </div>
                </div>
              </div>

              {/* Calculation Mode Tabs */}
              <div className="space-y-1.5">
                <label className="text-[11px] uppercase text-zinc-400">Result Definition Mode</label>
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5">
                  {(
                    [
                      { id: "auto", label: "Auto" },
                      { id: "meta_event", label: "Meta Event" },
                      { id: "telegram_metric", label: "Telegram" },
                      { id: "formula", label: "Combine" },
                      { id: "manual", label: "Manual Build" },
                    ] as Array<{ id: CprMode; label: string }>
                  ).map((m) => (
                    <button
                      key={m.id}
                      onClick={() => setCprMode(m.id)}
                      className={`px-2.5 py-1.5 rounded border text-xs transition-colors ${
                        cprMode === m.id
                          ? "bg-zinc-100 text-zinc-950 border-zinc-100 font-semibold"
                          : "bg-zinc-950 text-zinc-300 border-zinc-800 hover:border-zinc-700"
                      }`}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Manual Result Input */}
              {cprMode === "manual" && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 bg-zinc-950 border border-zinc-800 rounded p-3">
                  <div className="space-y-1">
                    <label className="text-zinc-400">Manual Results Count</label>
                    <input
                      type="number"
                      min={0}
                      value={cprManualCount}
                      onChange={(e) => setCprManualCount(e.target.value)}
                      className="w-full bg-zinc-900 border border-zinc-700 rounded px-3 py-1.5 text-zinc-100 focus:outline-none focus:border-zinc-500"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-zinc-400">Custom Label (optional)</label>
                    <input
                      type="text"
                      placeholder="e.g. Trial Subscribes, Calls"
                      value={cprManualLabel}
                      onChange={(e) => setCprManualLabel(e.target.value)}
                      className="w-full bg-zinc-900 border border-zinc-700 rounded px-3 py-1.5 text-zinc-100 focus:outline-none focus:border-zinc-500"
                    />
                  </div>
                </div>
              )}

              {/* Custom Label for Event / Formula Modes */}
              {(cprMode === "meta_event" || cprMode === "telegram_metric" || cprMode === "formula") && (
                <div className="space-y-1">
                  <label className="text-zinc-400">Display Label Override (optional)</label>
                  <input
                    type="text"
                    placeholder="Leave blank to use event name"
                    value={cprManualLabel}
                    onChange={(e) => setCprManualLabel(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                  />
                </div>
              )}

              {/* All Meta Actions, Conversions & Telegram Events Breakdown */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] uppercase text-zinc-400">
                    {cprMode === "formula"
                      ? "Check events to sum into custom Result"
                      : "All Meta Insights & Telegram Events (Click to select)"}
                  </span>
                  <span className="text-[10px] text-zinc-500">
                    {(cprTarget.events_breakdown || []).length} metrics detected
                  </span>
                </div>

                <div className="border border-zinc-800 rounded overflow-hidden max-h-60 overflow-y-auto divide-y divide-zinc-800/70">
                  {(cprTarget.events_breakdown || []).length === 0 ? (
                    <div className="p-4 text-center text-zinc-500">
                      No Meta actions or Telegram metrics available yet. Filter by date or sync Meta Graph API.
                    </div>
                  ) : (
                    (cprTarget.events_breakdown || []).map((ev) => {
                      const isTelegram = ev.source === "telegram";
                      const isSelectedSingle =
                        (cprMode === "meta_event" || cprMode === "telegram_metric") &&
                        cprEventName === ev.action_type;
                      const isCheckedFormula =
                        cprMode === "formula" && cprFormulaEvents.includes(ev.action_type);
                      const active = isSelectedSingle || isCheckedFormula;

                      return (
                        <button
                          key={ev.action_type}
                          type="button"
                          onClick={() => {
                            if (cprMode === "formula") {
                              toggleFormulaEvent(ev.action_type);
                            } else {
                              setCprMode(isTelegram ? "telegram_metric" : "meta_event");
                              setCprEventName(ev.action_type);
                            }
                          }}
                          className={`w-full flex items-center justify-between px-3 py-2 text-left transition-colors ${
                            active ? "bg-zinc-800 text-zinc-100" : "bg-zinc-950/60 hover:bg-zinc-900 text-zinc-300"
                          }`}
                        >
                          <div className="flex items-center gap-2.5 min-w-0">
                            <span
                              className={`w-4 h-4 rounded border flex items-center justify-center shrink-0 ${
                                active
                                  ? "bg-zinc-100 border-zinc-100 text-zinc-950"
                                  : "border-zinc-700"
                              }`}
                            >
                              {active && <Check className="w-3 h-3" />}
                            </span>
                            <div className="min-w-0">
                              <div className="font-semibold truncate">{ev.label}</div>
                              <div className="text-[10px] text-zinc-500 truncate">
                                {ev.action_type} • {ev.source}
                              </div>
                            </div>
                          </div>
                          <div className="text-right shrink-0 ml-3">
                            <div className="font-semibold text-zinc-100">
                              {ev.value.toLocaleString()}
                            </div>
                            <div className="text-[10px] text-zinc-400">
                              {formatCurrency(ev.cost_per_action, cprTarget.currency)} / result
                            </div>
                          </div>
                        </button>
                      );
                    })
                  )}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 px-5 py-3.5 border-t border-zinc-800 bg-zinc-900">
              <button
                onClick={() => setCprTarget(null)}
                className="px-3 py-1.5 text-xs font-mono bg-zinc-950 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveCprRule}
                disabled={savingCpr}
                className="px-4 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors disabled:opacity-50"
              >
                {savingCpr ? "Saving..." : "Save CPR Rule"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Hierarchical Channel Mapping Modal (Campaign / Ad Set / Ad) */}
      {mappingTarget && (
        <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-md w-full p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <div>
                <h3 className="text-sm font-semibold text-zinc-100 font-sans">
                  Link{" "}
                  {mappingTarget.level === "campaign"
                    ? "Campaign"
                    : mappingTarget.level === "adset"
                    ? "Ad Set"
                    : "Individual Ad"}{" "}
                  to Channel
                </h3>
                <p className="text-[10px] font-mono text-zinc-500 mt-0.5">
                  Resolution priority: Ad → Ad Set → Campaign
                </p>
              </div>
              <button
                onClick={() => setMappingTarget(null)}
                className="text-zinc-400 hover:text-zinc-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="text-xs font-mono text-zinc-300 space-y-1">
              <div>
                {mappingTarget.level === "campaign"
                  ? "Campaign"
                  : mappingTarget.level === "adset"
                  ? "Ad Set"
                  : "Ad"}
                : <span className="text-zinc-100 font-semibold">{mappingTarget.name}</span>
              </div>
              <div className="text-[10px] text-zinc-500">ID: {mappingTarget.id}</div>
              {mappingTarget.level !== "campaign" &&
                mappingTarget.effectiveChannelTitle &&
                mappingTarget.mappingSource &&
                mappingTarget.mappingSource !== mappingTarget.level && (
                  <div className="text-[11px] text-zinc-400 bg-zinc-950 border border-zinc-800 rounded px-2.5 py-1.5 mt-1">
                    Currently inheriting:{" "}
                    <span className="text-zinc-200 font-semibold">
                      {mappingTarget.effectiveChannelTitle}
                    </span>{" "}
                    ({SOURCE_BADGE_LABELS[mappingTarget.mappingSource] || mappingTarget.mappingSource}).
                    Leave Unlinked below to keep inheriting, or pick a channel to override.
                  </div>
                )}
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-zinc-400 font-mono">Target Telegram Channel</label>
              <select
                value={selectedChannelForMap}
                onChange={(e) => setSelectedChannelForMap(e.target.value ? Number(e.target.value) : "")}
                className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600"
              >
                <option value="">
                  {mappingTarget.level === "campaign"
                    ? "— Unlinked / None —"
                    : "— Unlink Direct Override (Inherit Parent) —"}
                </option>
                {channels.map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.title} (ID: {ch.id})
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs text-zinc-400 font-mono">Associated Invite Link</label>
              <input
                type="text"
                placeholder="https://t.me/+AlphaFunnel21..."
                value={inviteLinkForMap}
                onChange={(e) => setInviteLinkForMap(e.target.value)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600"
              />
              <span className="text-[10px] text-zinc-500 font-mono">
                Join requests matching this link will be attributed at this level.
              </span>
            </div>

            <button
              onClick={handleSaveMapping}
              disabled={savingMap}
              className="w-full py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50"
            >
              {savingMap ? "Saving Attribution Link..." : "Save Attribution Link"}
            </button>
          </div>
        </div>
      )}

      {/* Add Campaign Modal */}
      {showAddModal && (
        <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-md w-full p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <h3 className="text-sm font-semibold text-zinc-100 font-sans">
                Register Meta Ad Campaign
              </h3>
              <button
                onClick={() => setShowAddModal(false)}
                className="text-zinc-400 hover:text-zinc-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3 font-mono text-xs">
              <div className="space-y-1">
                <label className="text-zinc-400">Campaign Name</label>
                <input
                  type="text"
                  placeholder="e.g. VIP Crypto Leads Q4"
                  value={newCampName}
                  onChange={(e) => setNewCampName(e.target.value)}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                />
              </div>

              <div className="space-y-1">
                <label className="text-zinc-400">Meta Campaign ID</label>
                <input
                  type="text"
                  placeholder="e.g. 120205819284999"
                  value={newCampId}
                  onChange={(e) => setNewCampId(e.target.value)}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                />
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="space-y-1">
                  <label className="text-zinc-400">Spend</label>
                  <input
                    type="number"
                    value={newCampSpend}
                    onChange={(e) => setNewCampSpend(Number(e.target.value))}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-zinc-400">Clicks</label>
                  <input
                    type="number"
                    value={newCampClicks}
                    onChange={(e) => setNewCampClicks(Number(e.target.value))}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-zinc-400">Impressions</label>
                  <input
                    type="number"
                    value={newCampImpressions}
                    onChange={(e) => setNewCampImpressions(Number(e.target.value))}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-zinc-400">Associated Channel</label>
                <select
                  value={newCampChannelId}
                  onChange={(e) => setNewCampChannelId(e.target.value ? Number(e.target.value) : "")}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                >
                  <option value="">— Select Target Channel —</option>
                  {channels.map((ch) => (
                    <option key={ch.id} value={ch.id}>
                      {ch.title} (ID: {ch.id})
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-zinc-400">Associated Invite Link</label>
                <input
                  type="text"
                  placeholder="https://t.me/+CampaignLink..."
                  value={newCampInviteLink}
                  onChange={(e) => setNewCampInviteLink(e.target.value)}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-600"
                />
              </div>
            </div>

            <button
              onClick={handleCreateCampaign}
              disabled={creatingCamp}
              className="w-full py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50"
            >
              {creatingCamp ? "Registering..." : "Register & Link Campaign"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
