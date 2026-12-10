import React, { useState, useEffect } from "react";
import {
  RefreshCw,
  Radio,
  AlertTriangle,
  ShieldCheck,
  Clock,
  Sun,
  Moon,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { getCurrentISTTime } from "../../lib/dateUtils";

export const Header: React.FC = () => {
  const {
    channels,
    selectedChannelId,
    setSelectedChannelId,
    floodWaitSeconds,
    refreshAll,
    selectedChannel,
    theme,
    toggleTheme,
  } = useApp();

  const [isRefreshing, setIsRefreshing] = useState(false);
  const [liveIST, setLiveIST] = useState<string>(getCurrentISTTime());

  useEffect(() => {
    const timer = setInterval(() => {
      setLiveIST(getCurrentISTTime());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const handleManualRefresh = async () => {
    setIsRefreshing(true);
    try {
      await refreshAll();
    } finally {
      setTimeout(() => setIsRefreshing(false), 500);
    }
  };

  return (
    <header className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-30">
      {/* Flood wait warning banner */}
      {floodWaitSeconds > 0 && (
        <div className="bg-zinc-900 border-b border-zinc-700 px-4 py-1.5 flex items-center justify-between text-xs text-zinc-300 font-mono">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-3.5 h-3.5 text-zinc-400 animate-pulse" />
            <span>Telegram MTProto Flood Wait cooldown active.</span>
          </div>
          <span className="font-semibold text-zinc-200">
            Resuming in {floodWaitSeconds}s
          </span>
        </div>
      )}

      <div className="h-14 px-6 flex items-center justify-between gap-4">
        {/* Left: Active Channel Picker */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-zinc-400 text-xs">
            <Radio className="w-4 h-4 text-zinc-400" />
            <span className="hidden sm:inline font-medium">Channel:</span>
          </div>

          <select
            value={selectedChannelId ?? ""}
            onChange={(e) => {
              const val = e.target.value;
              setSelectedChannelId(val ? Number(val) : null);
            }}
            className="bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs font-medium rounded px-3 py-1.5 focus:outline-none focus:border-zinc-600 cursor-pointer min-w-[220px]"
          >
            <option value="">— Global (All Channels) —</option>
            {channels.map((ch) => (
              <option key={ch.id} value={ch.id}>
                {ch.title} {ch.username ? `(@${ch.username})` : ""}
              </option>
            ))}
          </select>

          {selectedChannel ? (
            <div className="hidden md:flex items-center gap-1.5 text-[11px] font-mono text-zinc-400 bg-zinc-900 px-2 py-1 rounded border border-zinc-800">
              <ShieldCheck className="w-3 h-3 text-zinc-400" />
              <span>{selectedChannel.role}</span>
              {selectedChannel.member_count !== null && (
                <span className="text-zinc-500">• {selectedChannel.member_count?.toLocaleString()} members</span>
              )}
            </div>
          ) : (
            <div className="hidden md:flex items-center gap-1.5 text-[11px] font-mono text-zinc-300 bg-zinc-900 px-2.5 py-1 rounded border border-zinc-800">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
              <span>Global Overview ({channels.length} Channels)</span>
            </div>
          )}
        </div>

        {/* Right: Live IST Clock & Refresh */}
        <div className="flex items-center gap-2.5">
          {/* Live IST Time Pill */}
          <div
            className="flex items-center gap-1.5 px-2.5 py-1 bg-zinc-900 border border-zinc-800 rounded text-[11px] font-mono text-zinc-300"
            title="Current Indian Standard Time (Asia/Kolkata)"
          >
            <Clock className="w-3.5 h-3.5 text-zinc-400" />
            <span className="font-semibold">{liveIST}</span>
            <span className="text-[10px] text-zinc-500 font-bold">IST</span>
          </div>

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            className="flex items-center gap-1.5 text-xs bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 px-2.5 py-1.5 rounded font-medium transition-colors"
            title={theme === "dark" ? "Switch to Light Theme" : "Switch to Dark Theme"}
          >
            {theme === "dark" ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
            <span className="hidden sm:inline">{theme === "dark" ? "Light" : "Dark"}</span>
          </button>

          <button
            onClick={handleManualRefresh}
            disabled={isRefreshing}
            className="flex items-center gap-1.5 text-xs bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 px-3 py-1.5 rounded font-medium transition-colors disabled:opacity-50"
            title="Refresh All Data"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin text-zinc-100" : ""}`} />
            <span className="hidden sm:inline">Sync</span>
          </button>
        </div>
      </div>
    </header>
  );
};

