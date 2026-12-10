import React, { useEffect, useState } from "react";
import { TrendingUp } from "lucide-react";
import { fetchApi } from "../../lib/api";
import { Skeleton } from "../common/Skeleton";

interface DailyPoint {
  date: string;
  joined: number;
  left: number;
  total_followers: number | null;
}

interface ChannelTrendsResponse {
  summary: {
    total_joined: number;
    total_left: number;
    net_growth: number;
    latest_followers: number | null;
    notifications_enabled_pct: number | null;
  };
  daily: DailyPoint[];
}

interface Props {
  selectedChannelId: number | null;
  startDate?: string;
  endDate?: string;
  channels: Array<{ id: number; title: string }>;
  refreshKey?: number;
  parentLoading?: boolean;
}

export const MemberEventsSection: React.FC<Props> = ({
  selectedChannelId,
  startDate,
  endDate,
  refreshKey = 0,
  parentLoading = false,
}) => {
  const [trends, setTrends] = useState<ChannelTrendsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  useEffect(() => {
    if (parentLoading) {
      setLoading(true);
      return;
    }
    let active = true;
    const load = async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams();
        if (selectedChannelId !== null) params.set("channel_id", String(selectedChannelId));
        if (startDate && endDate) {
          params.set("start_date", startDate);
          params.set("end_date", endDate);
        }
        const res = await fetchApi<ChannelTrendsResponse>(`/analytics/trends?${params.toString()}`);
        if (active) setTrends(res);
      } catch {
        // handled gracefully via empty state
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [selectedChannelId, startDate, endDate, refreshKey, parentLoading]);

  const trendSummary = trends?.summary || {
    total_joined: 0,
    total_left: 0,
    net_growth: 0,
    latest_followers: null,
    notifications_enabled_pct: null,
  };

  // Oldest -> newest left-to-right based strictly on Dashboard's channel + dateRange filters
  const points = [...(trends?.daily || [])].reverse();

  const maxActivity = Math.max(1, ...points.map((p) => Math.max(p.joined, p.left)));
  const followerVals = points
    .map((p) => p.total_followers)
    .filter((v): v is number => v !== null && v !== undefined);
  const minFollowers = followerVals.length > 0 ? Math.min(...followerVals) : 0;
  const maxFollowers = followerVals.length > 0 ? Math.max(...followerVals) : 1;
  const followerSpan = Math.max(1, maxFollowers - minFollowers);

  const svgW = 960;
  const svgH = 220;
  const padL = 42;
  const padR = 54;
  const padT = 18;
  const padB = 22;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;

  const getX = (i: number) =>
    padL + (points.length > 1 ? (i / (points.length - 1)) * plotW : plotW / 2);
  const getActY = (v: number) => padT + plotH - (v / maxActivity) * plotH;
  const getFolY = (v: number) =>
    padT + plotH - ((v - minFollowers) / followerSpan) * plotH;

  const joinedPath = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${getX(i).toFixed(1)},${getActY(p.joined).toFixed(1)}`)
    .join(" ");
  const leftPath = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${getX(i).toFixed(1)},${getActY(p.left).toFixed(1)}`)
    .join(" ");

  const followerCoords = points
    .map((p, i) =>
      p.total_followers !== null
        ? { x: getX(i), y: getFolY(p.total_followers), val: p.total_followers, idx: i }
        : null
    )
    .filter((c): c is { x: number; y: number; val: number; idx: number } => c !== null);

  const followerPath = followerCoords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");

  const hovered = hoverIdx !== null ? points[hoverIdx] : null;

  return (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <TrendingUp className="w-4 h-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-zinc-100">
            Channel Activity &amp; Followers Trend ({points.length}D)
          </h3>
          {trendSummary.notifications_enabled_pct !== null && (
            <span className="text-[11px] font-mono text-zinc-400">
              • Notifications: <strong className="text-zinc-200">{trendSummary.notifications_enabled_pct}%</strong>
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-4 text-[11px] font-mono">
          <span className="flex items-center gap-1.5 text-emerald-400">
            <span className="w-3 h-0.5 bg-emerald-500 inline-block" /> Joined ({trendSummary.total_joined})
          </span>
          <span className="flex items-center gap-1.5 text-amber-400">
            <span className="w-3 h-0.5 bg-amber-500 inline-block" /> Left ({trendSummary.total_left})
          </span>
          <span className="flex items-center gap-1.5 text-sky-400">
            <span className="w-3 h-0.5 border-t-2 border-dashed border-sky-500 inline-block" /> Followers (
            {trendSummary.latest_followers !== null ? trendSummary.latest_followers.toLocaleString() : "—"})
          </span>
        </div>
      </div>

      {parentLoading || loading ? (
        <Skeleton className="h-64 w-full" />
      ) : points.length === 0 ? (
        <div className="py-10 text-center text-xs font-mono text-zinc-500">
          No daily stats available for the selected channel / date range.
        </div>
      ) : (
        <>
          <div className="h-4 flex items-center justify-between text-[11px] font-mono text-zinc-400">
            {hovered ? (
              <span>
                {hovered.date}:{" "}
                <strong className="text-emerald-400">+{hovered.joined} joined</strong> •{" "}
                <strong className="text-amber-400">-{hovered.left} left</strong> •{" "}
                <strong className="text-sky-400">
                  {hovered.total_followers !== null
                    ? `${hovered.total_followers.toLocaleString()} followers`
                    : "—"}
                </strong>
              </span>
            ) : (
              <span>Hover over the chart to inspect daily values</span>
            )}
            <span className="text-zinc-500">
              Net Growth: {trendSummary.net_growth >= 0 ? `+${trendSummary.net_growth}` : trendSummary.net_growth}
            </span>
          </div>

          <div className="w-full h-56">
            <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full h-full overflow-visible">
              <defs>
                <linearGradient id="followersGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#0284c7" stopOpacity="0.16" />
                  <stop offset="100%" stopColor="#0284c7" stopOpacity="0.01" />
                </linearGradient>
              </defs>
              {/* Horizontal grid lines */}
              {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
                const y = padT + plotH - ratio * plotH;
                const actLabel = Math.round(ratio * maxActivity);
                const folLabel = Math.round(minFollowers + ratio * followerSpan);
                return (
                  <g key={ratio}>
                    <line
                      x1={padL}
                      y1={y}
                      x2={svgW - padR}
                      y2={y}
                      stroke="#27272a"
                      className="chart-grid-line"
                      strokeDasharray="3 3"
                    />
                    <text
                      x={padL - 6}
                      y={y + 3}
                      textAnchor="end"
                      className="chart-axis-left fill-zinc-500 text-[10px] font-mono"
                    >
                      {actLabel}
                    </text>
                    {followerVals.length > 0 && (
                      <text
                        x={svgW - padR + 6}
                        y={y + 3}
                        textAnchor="start"
                        className="chart-axis-right fill-sky-400/80 text-[10px] font-mono"
                      >
                        {folLabel.toLocaleString()}
                      </text>
                    )}
                  </g>
                );
              })}

              {/* Followers subtle area fill */}
              {followerCoords.length > 1 && (
                <path
                  d={`${followerPath} L${followerCoords[followerCoords.length - 1].x.toFixed(1)},${(padT + plotH).toFixed(1)} L${followerCoords[0].x.toFixed(1)},${(padT + plotH).toFixed(1)} Z`}
                  fill="url(#followersGrad)"
                />
              )}

              {/* Followers line (dashed ocean-blue) */}
              {followerPath && (
                <path
                  d={followerPath}
                  fill="none"
                  stroke="#0284c7"
                  strokeWidth="2.2"
                  strokeDasharray="5 4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* Joined line (rich emerald) */}
              {points.length > 1 && (
                <path
                  d={joinedPath}
                  fill="none"
                  stroke="#059669"
                  strokeWidth="2.4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* Left line (warm amber) */}
              {points.length > 1 && (
                <path
                  d={leftPath}
                  fill="none"
                  stroke="#d97706"
                  strokeWidth="2.4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* Hover crosshair + interactive points */}
              {hoverIdx !== null && (
                <line
                  x1={getX(hoverIdx)}
                  y1={padT}
                  x2={getX(hoverIdx)}
                  y2={padT + plotH}
                  stroke="#52525b"
                  className="chart-crosshair"
                  strokeDasharray="2 2"
                />
              )}

              {points.map((p, i) => {
                const cx = getX(i);
                const jy = getActY(p.joined);
                const ly = getActY(p.left);
                const fy = p.total_followers !== null ? getFolY(p.total_followers) : null;
                const isHover = hoverIdx === i || points.length === 1;
                const hitW = points.length > 1 ? plotW / points.length : plotW;
                return (
                  <g
                    key={p.date}
                    onMouseEnter={() => setHoverIdx(i)}
                    onMouseLeave={() => setHoverIdx(null)}
                    className="cursor-pointer"
                  >
                    <rect
                      x={cx - hitW / 2}
                      y={padT}
                      width={Math.max(8, hitW)}
                      height={plotH}
                      fill="transparent"
                    />
                    <circle cx={cx} cy={jy} r={isHover ? 4.5 : 2} fill="#059669" />
                    <circle cx={cx} cy={ly} r={isHover ? 4.5 : 2} fill="#d97706" />
                    {fy !== null && (
                      <circle cx={cx} cy={fy} r={isHover ? 4 : 1.8} fill="#0284c7" />
                    )}
                  </g>
                );
              })}
            </svg>
          </div>

          <div className="flex justify-between text-[10px] font-mono text-zinc-500 px-10">
            <span>{points[0]?.date}</span>
            {points.length > 2 && <span>{points[Math.floor(points.length / 2)]?.date}</span>}
            {points.length > 1 && <span>{points[points.length - 1]?.date}</span>}
          </div>
        </>
      )}
    </div>
  );
};
