import React, { useEffect, useState, useCallback } from "react";
import { TableSkeleton } from "../components/common/Skeleton";
import {
  Check,
  X,
  UserCheck,
  UserX,
  Search,
  Filter,
  CheckCheck,
  Shield,
  ExternalLink,
  RefreshCw,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi } from "../lib/api";
import { formatIST } from "../lib/dateUtils";
import { TablePagination } from "../components/common/TablePagination";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import type { JoinRequestItem, BatchActionResult } from "../types/api";

export const RequestsView: React.FC = () => {
  const { selectedChannelId, showToast } = useApp();
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);
  const [requests, setRequests] = useState<JoinRequestItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<"pending" | "approved" | "declined">("pending");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedUserIds, setSelectedUserIds] = useState<number[]>([]);
  const [processing, setProcessing] = useState(false);
  const [syncing, setSyncing] = useState(false);

  // Pagination state (default 20, dynamic)
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const loadRequests = useCallback(async () => {
    if (!selectedChannelId) {
      setRequests([]);
      setTotal(0);
      setTotalPages(1);
      return;
    }
    setLoading(true);
    try {
      let url = `/channels/${selectedChannelId}/join-requests?status=${statusFilter}&page=${page}&page_size=${pageSize}&live=true`;
      if (searchQuery.trim()) {
        url += `&search=${encodeURIComponent(searchQuery.trim())}`;
      }
      if (dateRange?.start && dateRange?.end) {
        url += `&start_date=${encodeURIComponent(dateRange.start)}&end_date=${encodeURIComponent(dateRange.end)}`;
      }
      const res = await fetchApi<any>(url);
      const items = Array.isArray(res) ? res : res?.items || [];
      const totalCount = res?.total ?? (res?.pagination?.total ?? items.length);
      const pagesCount = res?.total_pages ?? (res?.pagination?.total_pages ?? Math.max(1, Math.ceil(totalCount / pageSize)));
      setRequests(items);
      setTotal(totalCount);
      setTotalPages(pagesCount);
      setSelectedUserIds([]);
    } catch (err: any) {
      showToast(err?.message || "Failed to load join requests", "error");
    } finally {
      setLoading(false);
    }
  }, [selectedChannelId, statusFilter, page, pageSize, searchQuery, dateRange, showToast]);

  useEffect(() => {
    loadRequests();
  }, [loadRequests]);

  // Single Approve / Decline
  const handleSingleAction = async (channelId: number, userId: number, action: "approve" | "decline") => {
    setProcessing(true);
    try {
      await postApi(`/channels/${channelId}/join-requests/${userId}/${action}`);
      showToast(`User ${userId} successfully ${action}d`, "success");
      loadRequests();
    } catch (err: any) {
      showToast(err?.response?.data?.message || `Failed to ${action} user`, "error");
    } finally {
      setProcessing(false);
    }
  };

  // Batch Approve / Decline
  const handleBatchAction = async (action: "approve" | "decline") => {
    if (selectedUserIds.length === 0) return;
    if (!selectedChannelId) {
      showToast("Please select a specific channel from header for batch operations", "error");
      return;
    }

    setProcessing(true);
    try {
      const res = await postApi<any>(
        `/channels/${selectedChannelId}/join-requests/batch`,
        {
          user_ids: selectedUserIds,
          action: action,
        }
      );
      showToast(
        `Batch ${action} complete: ${res.successful_count} succeeded, ${res.failed_count} failed`,
        res.failed_count > 0 ? "error" : "success"
      );
      loadRequests();
    } catch (err: any) {
      showToast(err?.response?.data?.message || `Batch ${action} failed`, "error");
    } finally {
      setProcessing(false);
    }
  };

  // Bulk All Approve / Decline
  const handleBulkAll = async (action: "approve" | "decline") => {
    if (!selectedChannelId) {
      showToast("Please select a specific channel in the header to approve all", "error");
      return;
    }
    const confirmed = window.confirm(
      `Are you sure you want to ${action.toUpperCase()} ALL pending join requests for this channel?`
    );
    if (!confirmed) return;

    setProcessing(true);
    try {
      const res = await postApi<any>(`/channels/${selectedChannelId}/join-requests/${action}-all`);
      showToast(`Processed: ${res.message || "Done"}`, "success");
      loadRequests();
    } catch (err: any) {
      showToast(err?.response?.data?.message || `Bulk ${action} failed`, "error");
    } finally {
      setProcessing(false);
    }
  };

  // Sync latest join requests directly from Telegram MTProto
  const handleSyncFromTelegram = async () => {
    if (!selectedChannelId) {
      showToast("Please select a specific channel from header", "error");
      return;
    }
    setSyncing(true);
    try {
      const res = await postApi<any>(`/channels/${selectedChannelId}/join-requests/sync`);
      showToast(`Synced ${res?.synced_count ?? res?.total_found ?? 0} join requests from Telegram`, "success");
      await loadRequests();
    } catch (err: any) {
      showToast(err?.response?.data?.message || err?.message || "Failed to sync from Telegram", "error");
    } finally {
      setSyncing(false);
    }
  };

  // Selection toggle
  const toggleSelectUser = (id: number) => {
    setSelectedUserIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const toggleSelectAll = () => {
    if (selectedUserIds.length === filteredRequests.length) {
      setSelectedUserIds([]);
    } else {
      setSelectedUserIds(filteredRequests.map((r) => r.telegram_user_id));
    }
  };

  // Backend handles search and IST date filtering cleanly across all pages
  const filteredRequests = requests;

  return (
    <div className="space-y-4 max-w-7xl mx-auto">
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Join Requests Queue
          </h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Audit requester profiles, invite link attribution, and approve or decline access
          </p>
        </div>

        {/* Global Action Buttons */}
        <div className="flex items-center gap-2">
          {selectedChannelId && (
            <button
              onClick={handleSyncFromTelegram}
              disabled={syncing || loading}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors disabled:opacity-50"
              title="Pull latest pending requests directly from Telegram"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
              <span>{syncing ? "Syncing..." : "Sync from Telegram"}</span>
            </button>
          )}

          {statusFilter === "pending" && selectedChannelId && (
            <>
              <button
                onClick={() => handleBulkAll("approve")}
                disabled={processing}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors disabled:opacity-50"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                <span>Approve All</span>
              </button>
              <button
                onClick={() => handleBulkAll("decline")}
                disabled={processing}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors disabled:opacity-50"
              >
                <X className="w-3.5 h-3.5 text-zinc-400" />
                <span>Decline All</span>
              </button>
            </>
          )}
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-zinc-900/50 p-2.5 rounded border border-zinc-800">
        <div className="flex items-center gap-2">
          {/* Status Tabs */}
          {(["pending", "approved", "declined"] as const).map((st) => (
            <button
              key={st}
              onClick={() => {
                setStatusFilter(st);
                setPage(1);
              }}
              className={`px-3 py-1 text-xs font-mono uppercase rounded transition-colors ${
                statusFilter === st
                  ? "bg-zinc-800 text-zinc-100 font-semibold border border-zinc-700"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {st}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Local Date Range Filter */}
          <div className="w-56 sm:w-64">
            <DateRangePicker
              value={dateRange}
              onChange={(range) => {
                setDateRange(range as DateRangeValue | null);
                setPage(1);
              }}
              placeholder="Filter by request date"
            />
          </div>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-zinc-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search name, @handle, ID..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setPage(1);
              }}
              className="bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs rounded pl-8 pr-3 py-1.5 w-60 focus:outline-none focus:border-zinc-600 font-mono placeholder:text-zinc-400"
            />
          </div>
          <button
            onClick={() => {
              if (selectedChannelId) {
                handleSyncFromTelegram();
              } else {
                loadRequests();
              }
            }}
            disabled={syncing || loading}
            className="p-1.5 rounded border border-zinc-800 bg-zinc-900 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 transition-colors disabled:opacity-50"
            title="Sync latest from Telegram and refresh"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing || loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {/* Batch action banner */}
      {selectedUserIds.length > 0 && statusFilter === "pending" && (
        <div className="bg-zinc-900 border border-zinc-700/80 px-4 py-2 rounded flex items-center justify-between text-xs font-mono text-zinc-200">
          <span>{selectedUserIds.length} users selected</span>
          <div className="flex items-center gap-2">
            <button
              onClick={() => handleBatchAction("approve")}
              disabled={processing}
              className="px-3 py-1 bg-zinc-100 text-zinc-950 font-semibold rounded hover:bg-zinc-200 transition-colors disabled:opacity-50"
            >
              Approve Selected
            </button>
            <button
              onClick={() => handleBatchAction("decline")}
              disabled={processing}
              className="px-3 py-1 bg-zinc-800 text-zinc-300 border border-zinc-700 rounded hover:bg-zinc-700 transition-colors disabled:opacity-50"
            >
              Decline Selected
            </button>
          </div>
        </div>
      )}

      {/* Table */}
      <div className="bg-zinc-900/30 border border-zinc-800 rounded overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="bg-zinc-900/80 border-b border-zinc-800 text-zinc-400 font-mono text-[11px] uppercase">
            <tr>
              {statusFilter === "pending" && (
                <th className="py-2.5 px-3 w-8">
                  <input
                    type="checkbox"
                    checked={
                      filteredRequests.length > 0 &&
                      selectedUserIds.length === filteredRequests.length
                    }
                    onChange={toggleSelectAll}
                    className="accent-zinc-100 rounded"
                  />
                </th>
              )}
              <th className="py-2.5 px-3">Requester</th>
              <th className="py-2.5 px-3">Telegram ID</th>
              <th className="py-2.5 px-3">Bio / Details</th>
              <th className="py-2.5 px-3">Invite Link</th>
              <th className="py-2.5 px-3">Requested At</th>
              <th className="py-2.5 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800/60 font-mono text-zinc-300">
            {loading ? (
              <TableSkeleton rows={6} columns={7} />
            ) : filteredRequests.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-12 text-center text-zinc-400">
                  No {statusFilter} join requests found.
                </td>
              </tr>
            ) : (
              filteredRequests.map((req) => (
                <tr key={req.id} className="hover:bg-zinc-900/40 transition-colors">
                  {statusFilter === "pending" && (
                    <td className="py-2.5 px-3">
                      <input
                        type="checkbox"
                        checked={selectedUserIds.includes(req.telegram_user_id)}
                        onChange={() => toggleSelectUser(req.telegram_user_id)}
                        className="accent-zinc-100 rounded"
                      />
                    </td>
                  )}
                  <td className="py-2.5 px-3 font-sans">
                    <div className="font-medium text-zinc-100">
                      {req.first_name} {req.last_name || ""}
                    </div>
                    {req.username ? (
                      <div className="text-[11px] font-mono text-zinc-400">@{req.username}</div>
                    ) : (
                      <div className="text-[11px] font-mono text-zinc-400">No handle</div>
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400">{req.telegram_user_id}</td>
                  <td className="py-2.5 px-3 max-w-xs truncate text-zinc-400 font-sans">
                    {req.is_premium && (
                      <span className="inline-block px-1.5 py-0.5 rounded text-[10px] font-mono bg-zinc-800 text-zinc-200 border border-zinc-700 mr-2">
                        Premium
                      </span>
                    )}
                    {req.bio || "—"}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400">
                    {req.invite_link ? (
                      <span className="font-mono text-[11px] text-zinc-300 underline underline-offset-2">
                        {req.invite_link.replace("https://t.me/+", "+")}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400 text-[11px] font-mono">
                    <div>{formatIST(req.requested_at)}</div>
                    {(req as any).processed_at && (
                      <div className="text-[10px] text-emerald-400/90 mt-0.5">
                        {req.status === "approved" ? "Approved" : "Declined"}:{" "}
                        {formatIST((req as any).processed_at)}
                      </div>
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-right">
                    {req.status === "pending" ? (
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() =>
                            handleSingleAction(req.channel_id, req.telegram_user_id, "approve")
                          }
                          disabled={processing}
                          className="p-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-200 border border-zinc-700 disabled:opacity-50"
                          title="Approve"
                        >
                          <Check className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() =>
                            handleSingleAction(req.channel_id, req.telegram_user_id, "decline")
                          }
                          disabled={processing}
                          className="p-1 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 border border-zinc-800 disabled:opacity-50"
                          title="Decline"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <div className="flex flex-col items-end gap-1">
                        <span className="text-[10px] uppercase font-semibold px-2 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-zinc-400">
                          {req.status}
                        </span>
                        {(req as any).latest_member_event && (
                          <span className="text-[10px] text-zinc-400">
                            {(req as any).latest_member_event}
                            {(req as any).latest_member_event_at
                              ? ` • ${formatIST((req as any).latest_member_event_at)}`
                              : ""}
                          </span>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>

        {/* Dynamic Pagination Bar (Rows per page in bottom left corner) */}
        <TablePagination
          page={page}
          pageSize={pageSize}
          total={total}
          totalPages={totalPages}
          onPageChange={(newPage) => setPage(newPage)}
          onPageSizeChange={(newSize) => {
            setPageSize(newSize);
            setPage(1);
          }}
          loading={loading}
        />
      </div>
    </div>
  );
};

