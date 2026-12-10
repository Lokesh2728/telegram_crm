import React from "react";

interface SkeletonProps {
  className?: string;
}

export const Skeleton: React.FC<SkeletonProps> = ({ className = "" }) => (
  <div className={`animate-pulse rounded bg-zinc-800/70 ${className}`} />
);

export const StatCardsSkeleton: React.FC<{ count?: number; columnsClass?: string }> = ({
  count = 4,
  columnsClass = "grid-cols-2 md:grid-cols-4",
}) => (
  <div className={`grid ${columnsClass} gap-3`}>
    {Array.from({ length: count }).map((_, idx) => (
      <div
        key={idx}
        className="bg-zinc-900/40 border border-zinc-800 rounded p-4 space-y-2.5"
      >
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-6 w-28" />
        <Skeleton className="h-2.5 w-32" />
      </div>
    ))}
  </div>
);

export const TableSkeleton: React.FC<{ rows?: number; columns?: number }> = ({
  rows = 6,
  columns = 6,
}) => (
  <>
    {Array.from({ length: rows }).map((_, rIdx) => (
      <tr key={rIdx} className="border-b border-zinc-800/60">
        {Array.from({ length: columns }).map((__, cIdx) => (
          <td key={cIdx} className="py-3 px-3">
            <Skeleton
              className={`h-3.5 ${
                cIdx === 0 ? "w-36" : cIdx === columns - 1 ? "w-14 ml-auto" : "w-20"
              }`}
            />
          </td>
        ))}
      </tr>
    ))}
  </>
);

export const CardGridSkeleton: React.FC<{ count?: number; columnsClass?: string }> = ({
  count = 6,
  columnsClass = "grid-cols-1 md:grid-cols-2 lg:grid-cols-3",
}) => (
  <div className={`grid ${columnsClass} gap-3`}>
    {Array.from({ length: count }).map((_, idx) => (
      <div
        key={idx}
        className="bg-zinc-900/40 border border-zinc-800 rounded p-4 space-y-3"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="space-y-1.5 flex-1">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-2.5 w-28" />
          </div>
          <Skeleton className="h-4 w-16" />
        </div>
        <div className="space-y-1.5">
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-3/4" />
        </div>
        <div className="pt-2 border-t border-zinc-800/80 flex gap-2">
          <Skeleton className="h-7 flex-1" />
          <Skeleton className="h-7 w-16" />
        </div>
      </div>
    ))}
  </div>
);
