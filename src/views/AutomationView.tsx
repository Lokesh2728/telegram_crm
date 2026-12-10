import React, { useEffect, useState, useCallback } from "react";
import { TableSkeleton } from "../components/common/Skeleton";
import {
  Cpu,
  Play,
  Pause,
  RefreshCw,
  Clock,
  AlertCircle,
  CheckCircle2,
  Sliders,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi, patchApi } from "../lib/api";
import { formatISTTime } from "../lib/dateUtils";
import type { ScheduledJobItem } from "../types/api";

export const AutomationView: React.FC = () => {
  const { showToast } = useApp();
  const [jobs, setJobs] = useState<ScheduledJobItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [runningJobId, setRunningJobId] = useState<number | null>(null);
  const [editingJob, setEditingJob] = useState<ScheduledJobItem | null>(null);
  const [editInterval, setEditInterval] = useState<number>(300);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchApi<any>("/jobs");
      const items = Array.isArray(data) ? data : data?.items || [];
      setJobs(items);
    } catch (err: any) {
      showToast(err?.message || "Failed to load automation jobs", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  // Trigger manual immediate execution
  const handleTriggerRun = async (job: ScheduledJobItem) => {
    setRunningJobId(job.id);
    try {
      const res = await postApi<any>(`/jobs/${job.job_name}/trigger`);
      showToast(res.message || `Job execution triggered`, "success");
      loadJobs();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Job trigger failed", "error");
    } finally {
      setRunningJobId(null);
    }
  };

  // Toggle Pause / Resume
  const handleToggleEnable = async (job: ScheduledJobItem) => {
    try {
      await postApi(`/jobs/${job.job_name}/toggle`, {
        enabled: !job.is_enabled,
      });
      showToast(`Job ${job.job_name} ${job.is_enabled ? "paused" : "enabled"}`, "success");
      loadJobs();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to toggle job state", "error");
    }
  };

  // Update Interval
  const handleSaveInterval = async () => {
    if (!editingJob) return;
    try {
      await postApi("/jobs", {
        job_name: editingJob.job_name,
        interval_seconds: Number(editInterval),
        is_enabled: editingJob.is_enabled,
      });
      showToast(`Interval for ${editingJob.job_name} updated to ${editInterval}s`, "success");
      setEditingJob(null);
      loadJobs();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to update interval", "error");
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">
            Background Automation Scheduler
          </h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Non-blocking asyncio workers running periodic join request scans, metrics aggregation & CRM sync
          </p>
        </div>

        <button
          onClick={loadJobs}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Jobs Table */}
      <div className="bg-zinc-900/30 border border-zinc-800 rounded overflow-hidden">
        <table className="w-full text-left text-xs font-mono">
          <thead className="bg-zinc-900/80 border-b border-zinc-800 text-zinc-400 text-[11px] uppercase">
            <tr>
              <th className="py-2.5 px-3">Job Name</th>
              <th className="py-2.5 px-3">Type</th>
              <th className="py-2.5 px-3">Interval</th>
              <th className="py-2.5 px-3">Status</th>
              <th className="py-2.5 px-3">Last Run</th>
              <th className="py-2.5 px-3">Runs / Failures</th>
              <th className="py-2.5 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800/60 text-zinc-300">
            {loading ? (
              <TableSkeleton rows={4} columns={7} />
            ) : jobs.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-12 text-center text-zinc-400">
                  No automated jobs registered in the database.
                </td>
              </tr>
            ) : (
              jobs.map((job) => (
                <tr key={job.id} className="hover:bg-zinc-900/40 transition-colors">
                  <td className="py-2.5 px-3 font-sans font-medium text-zinc-100">
                    <div>{job.job_name}</div>
                    {job.last_error && (
                      <div className="text-[10px] text-zinc-400 font-mono truncate max-w-xs mt-0.5">
                        Error: {job.last_error}
                      </div>
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400">{job.job_type}</td>
                  <td className="py-2.5 px-3">
                    <button
                      onClick={() => {
                        setEditingJob(job);
                        setEditInterval(job.interval_seconds);
                      }}
                      className="hover:underline text-zinc-300 flex items-center gap-1"
                      title="Click to edit interval"
                    >
                      <span>{job.interval_seconds}s</span>
                      <Sliders className="w-2.5 h-2.5 text-zinc-500" />
                    </button>
                  </td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`text-[10px] uppercase font-semibold px-2 py-0.5 rounded ${
                        job.is_enabled
                          ? "bg-zinc-800 text-zinc-200 border border-zinc-700"
                          : "bg-zinc-900 text-zinc-500 border border-zinc-800"
                      }`}
                    >
                      {job.is_enabled ? job.status : "PAUSED"}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400 text-[11px] font-mono">
                    {job.last_run_at ? formatISTTime(job.last_run_at) : "Never"}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400 text-[11px]">
                    {job.total_runs} /{" "}
                    <span className={job.total_failures > 0 ? "text-zinc-200 font-semibold" : ""}>
                      {job.total_failures}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => handleTriggerRun(job)}
                        disabled={runningJobId === job.id}
                        className="px-2 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-[11px] font-mono flex items-center gap-1 disabled:opacity-50"
                        title="Run now immediately"
                      >
                        <Play className={`w-3 h-3 ${runningJobId === job.id ? "animate-spin" : ""}`} />
                        <span>Run</span>
                      </button>

                      <button
                        onClick={() => handleToggleEnable(job)}
                        className="p-1 rounded bg-zinc-900 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 border border-zinc-800"
                        title={job.is_enabled ? "Pause Job" : "Enable Job"}
                      >
                        {job.is_enabled ? (
                          <Pause className="w-3.5 h-3.5" />
                        ) : (
                          <Play className="w-3.5 h-3.5" />
                        )}
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Edit Interval Modal */}
      {editingJob && (
        <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-sm w-full p-5 space-y-4 shadow-xl font-mono">
            <h3 className="text-sm font-semibold text-zinc-100 font-sans">
              Adjust Runner Interval
            </h3>
            <p className="text-xs text-zinc-400">
              Job: <span className="text-zinc-200">{editingJob.job_name}</span>
            </p>

            <div className="space-y-1.5">
              <label className="text-xs text-zinc-400">Interval (Seconds)</label>
              <input
                type="number"
                min={30}
                max={86400}
                value={editInterval}
                onChange={(e) => setEditInterval(Number(e.target.value))}
                className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs text-zinc-200 focus:outline-none focus:border-zinc-600"
              />
            </div>

            <div className="flex items-center gap-2 pt-2">
              <button
                onClick={handleSaveInterval}
                className="flex-1 py-1.5 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors"
              >
                Save
              </button>
              <button
                onClick={() => setEditingJob(null)}
                className="flex-1 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

