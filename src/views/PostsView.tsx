import React, { useEffect, useState, useCallback } from "react";
import { CardGridSkeleton } from "../components/common/Skeleton";
import {
  FileText,
  Eye,
  Share2,
  MessageSquare,
  Smile,
  RefreshCw,
  Pin,
  Calendar,
  Layers,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi } from "../lib/api";
import { formatIST } from "../lib/dateUtils";
import { TablePagination } from "../components/common/TablePagination";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import type { PostItem, ChannelPostStats } from "../types/api";

export const PostsView: React.FC = () => {
  const {
    selectedChannelId,
    selectedChannel,
    showToast,
  } = useApp();
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);
  const [posts, setPosts] = useState<PostItem[]>([]);
  const [stats, setStats] = useState<ChannelPostStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [fetchingFromTg, setFetchingFromTg] = useState(false);

  // Pagination state (default 20, dynamic)
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const loadPosts = useCallback(async () => {
    if (!selectedChannelId) return;
    setLoading(true);
    try {
      const dateParam =
        dateRange?.start && dateRange?.end
          ? `&start_date=${encodeURIComponent(dateRange.start)}&end_date=${encodeURIComponent(dateRange.end)}`
          : "";
      const statsDateParam =
        dateRange?.start && dateRange?.end
          ? `?start_date=${encodeURIComponent(dateRange.start)}&end_date=${encodeURIComponent(dateRange.end)}`
          : "";

      const [postsRes, statsRes] = await Promise.allSettled([
        fetchApi<any>(`/channels/${selectedChannelId}/posts?page=${page}&page_size=${pageSize}${dateParam}`),
        fetchApi<ChannelPostStats>(`/channels/${selectedChannelId}/posts/stats${statsDateParam}`),
      ]);

      if (postsRes.status === "fulfilled") {
        const pData = postsRes.value;
        const items = Array.isArray(pData) ? pData : pData?.items || [];
        const totalCount = pData?.total ?? (pData?.pagination?.total ?? items.length);
        const pagesCount = pData?.total_pages ?? (pData?.pagination?.total_pages ?? Math.max(1, Math.ceil(totalCount / pageSize)));
        setPosts(items);
        setTotal(totalCount);
        setTotalPages(pagesCount);
      }
      if (statsRes.status === "fulfilled") setStats(statsRes.value || null);
    } catch (err: any) {
      showToast(err?.message || "Failed to load channel posts", "error");
    } finally {
      setLoading(false);
    }
  }, [selectedChannelId, page, pageSize, dateRange, showToast]);

  useEffect(() => {
    loadPosts();
  }, [loadPosts]);

  const handleFetchFromTelegram = async () => {
    if (!selectedChannelId) {
      showToast("Please select a channel in the header first", "error");
      return;
    }

    setFetchingFromTg(true);
    try {
      const res = await postApi<any>(`/channels/${selectedChannelId}/posts/sync?limit=50`);
      showToast(
        `Retrieved: ${res.synced_count || res.fetched_count || 0} messages synced`,
        "success"
      );
      loadPosts();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to fetch posts from Telegram", "error");
    } finally {
      setFetchingFromTg(false);
    }
  };

  if (!selectedChannelId) {
    return (
      <div className="py-20 text-center space-y-2">
        <Layers className="w-8 h-8 text-zinc-600 mx-auto" />
        <h3 className="text-sm font-semibold text-zinc-300">No Channel Selected</h3>
        <p className="text-xs text-zinc-500 font-mono">
          Please select a Telegram channel from the top header dropdown to view its posts & analytics.
        </p>
      </div>
    );
  }

  const filteredPosts = posts;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Posts & Broadcast Analytics
          </h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Channel: <span className="text-zinc-200 font-semibold">{selectedChannel?.title}</span> • Inspect view velocity, reactions, and forwards
          </p>
        </div>

        <button
          onClick={handleFetchFromTelegram}
          disabled={fetchingFromTg}
          className="flex items-center gap-2 px-3 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${fetchingFromTg ? "animate-spin" : ""}`} />
          <span>{fetchingFromTg ? "Reading MTProto feed..." : "Fetch Latest 50 Posts"}</span>
        </button>
      </div>

      {/* Aggregate Stats */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="bg-zinc-900/50 border border-zinc-800 rounded p-3 space-y-1">
            <span className="text-[11px] font-mono text-zinc-400">Total Tracked Posts</span>
            <div className="text-xl font-bold font-mono text-zinc-100">{stats.total_posts}</div>
          </div>
          <div className="bg-zinc-900/50 border border-zinc-800 rounded p-3 space-y-1">
            <span className="text-[11px] font-mono text-zinc-400">Total Post Views</span>
            <div className="text-xl font-bold font-mono text-zinc-100">{stats.total_views.toLocaleString()}</div>
          </div>
          <div className="bg-zinc-900/50 border border-zinc-800 rounded p-3 space-y-1">
            <span className="text-[11px] font-mono text-zinc-400">Avg Views / Post</span>
            <div className="text-xl font-bold font-mono text-zinc-100">{stats.avg_views_per_post}</div>
          </div>
          <div className="bg-zinc-900/50 border border-zinc-800 rounded p-3 space-y-1">
            <span className="text-[11px] font-mono text-zinc-400">Total Reactions</span>
            <div className="text-xl font-bold font-mono text-zinc-100">{stats.total_reactions}</div>
          </div>
        </div>
      )}

      {/* Posts List & Date Filter */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-2 border-b border-zinc-800 gap-2">
          <span className="text-xs font-mono text-zinc-400">
            Showing {filteredPosts.length} posts {dateRange ? "(filtered by date)" : ""}
          </span>
          <div className="w-56 sm:w-64">
            <DateRangePicker
              value={dateRange}
              onChange={(range) => {
                setDateRange(range as DateRangeValue | null);
                setPage(1);
              }}
              placeholder="Filter posts by date"
            />
          </div>
        </div>

        {loading ? (
          <CardGridSkeleton count={4} columnsClass="grid-cols-1" />
        ) : filteredPosts.length === 0 ? (
          <div className="py-12 text-center text-xs text-zinc-500 font-mono bg-zinc-900/20 border border-zinc-800 rounded">
            No posts found matching the date range.
          </div>
        ) : (
          filteredPosts.map((post) => (
            <div
              key={post.id}
              className="bg-zinc-900/40 border border-zinc-800 rounded p-4 space-y-3 hover:border-zinc-700 transition-colors"
            >
              {/* Post Metadata row */}
              <div className="flex items-center justify-between text-xs font-mono text-zinc-400">
                <div className="flex items-center gap-2">
                  <span className="text-zinc-300 font-semibold">#{post.telegram_message_id}</span>
                  {post.is_pinned && (
                    <span className="flex items-center gap-1 text-[10px] bg-zinc-800 px-1.5 py-0.5 rounded text-zinc-300">
                      <Pin className="w-2.5 h-2.5" /> Pinned
                    </span>
                  )}
                  {post.media_type && (
                    <span className="text-[10px] uppercase bg-zinc-800/80 px-2 py-0.5 rounded text-zinc-300 border border-zinc-700">
                      {post.media_type}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1 text-[11px] font-mono text-zinc-400">
                  <Calendar className="w-3 h-3 text-zinc-500" />
                  <span>{formatIST(post.posted_at)}</span>
                </div>
              </div>

              {/* Message text snippet */}
              <div className="text-xs text-zinc-200 font-sans whitespace-pre-wrap leading-relaxed line-clamp-4">
                {post.message_text || <span className="italic text-zinc-600 font-mono">[Media only message without text]</span>}
              </div>

              {/* Metrics row */}
              <div className="pt-2 border-t border-zinc-800/60 flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
                <div className="flex items-center gap-4 text-zinc-400">
                  <span className="flex items-center gap-1.5" title="Views">
                    <Eye className="w-3.5 h-3.5 text-zinc-500" />
                    <span>{post.views_count.toLocaleString()}</span>
                  </span>
                  <span className="flex items-center gap-1.5" title="Forwards">
                    <Share2 className="w-3.5 h-3.5 text-zinc-500" />
                    <span>{post.forwards_count}</span>
                  </span>
                  <span className="flex items-center gap-1.5" title="Replies">
                    <MessageSquare className="w-3.5 h-3.5 text-zinc-500" />
                    <span>{post.replies_count}</span>
                  </span>
                </div>

                {/* Reactions breakdown pills */}
                {post.reactions_breakdown && Object.keys(post.reactions_breakdown).length > 0 && (
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {Object.entries(post.reactions_breakdown).map(([emoji, count]) => (
                      <span
                        key={emoji}
                        className="text-[11px] bg-zinc-950 border border-zinc-800 px-2 py-0.5 rounded text-zinc-300 flex items-center gap-1"
                      >
                        <span>{emoji}</span>
                        <span className="font-semibold text-zinc-400">{count}</span>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Dynamic Pagination Bar (Rows per page in bottom left corner) */}
      <div className="rounded border border-zinc-800 overflow-hidden">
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

