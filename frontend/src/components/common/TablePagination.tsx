import React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

export interface TablePaginationProps {
  page: number;
  pageSize: number;
  total: number;
  totalPages: number;
  onPageChange: (newPage: number) => void;
  onPageSizeChange: (newPageSize: number) => void;
  pageSizeOptions?: number[];
  loading?: boolean;
}

export const TablePagination: React.FC<TablePaginationProps> = ({
  page,
  pageSize,
  total,
  totalPages,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = [10, 20, 50, 100],
  loading = false,
}) => {
  const startItem = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const endItem = Math.min(page * pageSize, total);
  const effectiveTotalPages = Math.max(1, totalPages);

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-3 px-4 py-3 bg-zinc-950 border-t border-zinc-800 text-xs">
      {/* Table Bottom Left Corner: Rows-per-page selection + range counter */}
      <div className="flex items-center gap-3 text-zinc-400 font-mono w-full sm:w-auto justify-between sm:justify-start">
        <div className="flex items-center gap-1.5">
          <span className="text-zinc-400">Rows per page:</span>
          <select
            value={pageSize}
            onChange={(e) => onPageSizeChange(Number(e.target.value))}
            disabled={loading}
            className="bg-zinc-900 border border-zinc-800 hover:border-zinc-700 text-zinc-100 text-xs rounded px-2 py-1 font-mono focus:outline-none focus:ring-1 focus:ring-zinc-600 disabled:opacity-50 cursor-pointer"
          >
            {pageSizeOptions.map((opt) => (
              <option key={opt} value={opt} className="bg-zinc-900 text-zinc-200">
                {opt}
              </option>
            ))}
          </select>
        </div>
        <span className="text-zinc-500">|</span>
        <span className="text-zinc-400">
          Showing <span className="text-zinc-200">{startItem}</span>–<span className="text-zinc-200">{endItem}</span> of{" "}
          <span className="text-zinc-200">{total}</span>
        </span>
      </div>

      {/* Table Bottom Right Corner: Page navigation */}
      <div className="flex items-center gap-2 font-mono w-full sm:w-auto justify-end">
        <span className="text-zinc-400 text-xs mr-1">
          Page <span className="text-zinc-200">{page}</span> of{" "}
          <span className="text-zinc-200">{effectiveTotalPages}</span>
        </span>
        <button
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1 || loading}
          className="flex items-center gap-1 px-2.5 py-1 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 hover:border-zinc-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          title="Previous page"
        >
          <ChevronLeft className="w-3.5 h-3.5" />
          <span>Prev</span>
        </button>
        <button
          onClick={() => onPageChange(page + 1)}
          disabled={page >= effectiveTotalPages || loading}
          className="flex items-center gap-1 px-2.5 py-1 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 hover:border-zinc-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          title="Next page"
        >
          <span>Next</span>
          <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};

