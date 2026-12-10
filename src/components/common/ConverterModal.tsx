import React, { useState, useEffect } from "react";
import {
  X,
  Clock,
  ArrowRightLeft,
  Copy,
  Check,
  Calendar,
  DollarSign,
  Calculator,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import {
  formatIST,
  formatISTDate,
  formatISTTime,
  getCurrentISTTime,
  convertToISTDetails,
  IST_TIMEZONE,
} from "../../lib/dateUtils";

interface ConverterModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ConverterModal: React.FC<ConverterModalProps> = ({ isOpen, onClose }) => {
  const [activeTab, setActiveTab] = useState<"time" | "currency">("time");

  // Live IST Clock
  const [liveIST, setLiveIST] = useState<string>(getCurrentISTTime());
  useEffect(() => {
    const timer = setInterval(() => {
      setLiveIST(getCurrentISTTime());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  // Time Converter State
  const [timeInputType, setTimeInputType] = useState<"unix" | "datetime">("datetime");
  const [unixInput, setUnixInput] = useState<string>(Math.floor(Date.now() / 1000).toString());
  const [datetimeInput, setDatetimeInput] = useState<string>(
    new Date().toISOString().slice(0, 16)
  );
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Currency & Ads Metrics State
  const [usdRate, setUsdRate] = useState<number>(86.5);
  const [usdAmount, setUsdAmount] = useState<string>("100");
  const [inrAmount, setInrAmount] = useState<string>("8650");
  const [spendAmount, setSpendAmount] = useState<string>("5000");
  const [leadsCount, setLeadsCount] = useState<string>("120");

  if (!isOpen) return null;

  // Compute Converted Time
  const timeDetails =
    timeInputType === "unix"
      ? convertToISTDetails(unixInput)
      : convertToISTDetails(datetimeInput);

  const handleCopy = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleUsdChange = (val: string) => {
    setUsdAmount(val);
    const num = parseFloat(val);
    if (!isNaN(num)) {
      setInrAmount((num * usdRate).toFixed(2));
    } else {
      setInrAmount("");
    }
  };

  const handleInrChange = (val: string) => {
    setInrAmount(val);
    const num = parseFloat(val);
    if (!isNaN(num) && usdRate > 0) {
      setUsdAmount((num / usdRate).toFixed(2));
    } else {
      setUsdAmount("");
    }
  };

  // Cost per lead calculation
  const totalSpend = parseFloat(spendAmount) || 0;
  const totalLeads = parseFloat(leadsCount) || 0;
  const costPerLeadINR = totalLeads > 0 ? (totalSpend / totalLeads).toFixed(2) : "0.00";
  const costPerLeadUSD =
    totalLeads > 0 && usdRate > 0 ? (totalSpend / totalLeads / usdRate).toFixed(2) : "0.00";

  return (
    <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-zinc-900 border border-zinc-800 rounded-lg max-w-2xl w-full p-6 space-y-5 shadow-2xl font-mono text-zinc-100 animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded bg-zinc-800 border border-zinc-700/60 flex items-center justify-center text-zinc-100">
              <ArrowRightLeft className="w-4 h-4 text-zinc-300" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-zinc-100 flex items-center gap-2">
                <span>Dashboard Converter Studio</span>
                <span className="text-[10px] px-2 py-0.5 rounded bg-zinc-800 text-zinc-300 border border-zinc-700 uppercase">
                  IST (UTC+05:30)
                </span>
              </h3>
              <p className="text-[11px] text-zinc-400 font-sans">
                Indian Standard Time, Unix timestamps, and metrics conversion tools
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="text-zinc-500 hover:text-zinc-300 p-1 rounded hover:bg-zinc-800 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Live IST Banner */}
        <div className="flex items-center justify-between px-3.5 py-2.5 bg-zinc-950 border border-zinc-800 rounded text-xs">
          <div className="flex items-center gap-2 text-zinc-400">
            <Clock className="w-4 h-4 text-emerald-400 animate-pulse" />
            <span className="text-zinc-300">Live Indian Standard Time:</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-bold text-zinc-100 tracking-wider">
              {liveIST} IST
            </span>
            <span className="text-[10px] text-zinc-500">(Asia/Kolkata)</span>
          </div>
        </div>

        {/* Tab Switcher */}
        <div className="flex border-b border-zinc-800 text-xs">
          <button
            onClick={() => setActiveTab("time")}
            className={`pb-2 px-3 flex items-center gap-2 transition-colors border-b-2 ${
              activeTab === "time"
                ? "border-zinc-100 text-zinc-100 font-semibold"
                : "border-transparent text-zinc-500 hover:text-zinc-300"
            }`}
          >
            <Clock className="w-3.5 h-3.5" />
            <span>IST Time & Timestamp Converter</span>
          </button>
          <button
            onClick={() => setActiveTab("currency")}
            className={`pb-2 px-3 flex items-center gap-2 transition-colors border-b-2 ${
              activeTab === "currency"
                ? "border-zinc-100 text-zinc-100 font-semibold"
                : "border-transparent text-zinc-500 hover:text-zinc-300"
            }`}
          >
            <DollarSign className="w-3.5 h-3.5" />
            <span>USD / INR & Metrics Calculator</span>
          </button>
        </div>

        {/* TAB 1: TIME CONVERTER */}
        {activeTab === "time" && (
          <div className="space-y-4">
            {/* Input Selection */}
            <div className="flex items-center justify-between text-xs">
              <span className="text-zinc-400">Input Mode:</span>
              <div className="flex bg-zinc-950 border border-zinc-800 rounded p-0.5">
                <button
                  onClick={() => setTimeInputType("datetime")}
                  className={`px-3 py-1 rounded transition-colors text-[11px] ${
                    timeInputType === "datetime"
                      ? "bg-zinc-800 text-zinc-100 font-semibold"
                      : "text-zinc-500 hover:text-zinc-300"
                  }`}
                >
                  Date / Time Picker
                </button>
                <button
                  onClick={() => setTimeInputType("unix")}
                  className={`px-3 py-1 rounded transition-colors text-[11px] ${
                    timeInputType === "unix"
                      ? "bg-zinc-800 text-zinc-100 font-semibold"
                      : "text-zinc-500 hover:text-zinc-300"
                  }`}
                >
                  Unix Epoch (Seconds / ms)
                </button>
              </div>
            </div>

            {/* Input Field */}
            {timeInputType === "datetime" ? (
              <div className="space-y-1.5">
                <label className="text-xs text-zinc-400">Select Date & Time (UTC / Local)</label>
                <div className="flex gap-2">
                  <input
                    type="datetime-local"
                    value={datetimeInput}
                    onChange={(e) => setDatetimeInput(e.target.value)}
                    className="flex-1 bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs text-zinc-100 focus:outline-none focus:border-zinc-600"
                  />
                  <button
                    onClick={() => setDatetimeInput(new Date().toISOString().slice(0, 16))}
                    className="px-3 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs rounded transition-colors flex items-center gap-1.5"
                  >
                    <RefreshCw className="w-3 h-3" />
                    <span>Now</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-1.5">
                <label className="text-xs text-zinc-400">Enter Unix Epoch Timestamp (Seconds or ms)</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder="e.g. 1764055200"
                    value={unixInput}
                    onChange={(e) => setUnixInput(e.target.value)}
                    className="flex-1 bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs text-zinc-100 focus:outline-none focus:border-zinc-600"
                  />
                  <button
                    onClick={() => setUnixInput(Math.floor(Date.now() / 1000).toString())}
                    className="px-3 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs rounded transition-colors flex items-center gap-1.5"
                  >
                    <RefreshCw className="w-3 h-3" />
                    <span>Now</span>
                  </button>
                </div>
              </div>
            )}

            {/* Converted Output Cards */}
            {timeDetails ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 pt-1">
                {/* 1. Human IST */}
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-1">
                  <div className="flex items-center justify-between text-[10px] text-zinc-500 uppercase">
                    <span>Indian Standard Time (IST)</span>
                    <button
                      onClick={() => handleCopy(timeDetails.istFormatted, "ist_formatted")}
                      className="text-zinc-400 hover:text-zinc-200 flex items-center gap-1"
                    >
                      {copiedKey === "ist_formatted" ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3" />
                      )}
                      <span>Copy</span>
                    </button>
                  </div>
                  <div className="text-xs font-bold text-zinc-100">
                    {timeDetails.istFormatted}
                  </div>
                </div>

                {/* 2. IST ISO String */}
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-1">
                  <div className="flex items-center justify-between text-[10px] text-zinc-500 uppercase">
                    <span>IST ISO Offset (+05:30)</span>
                    <button
                      onClick={() => handleCopy(timeDetails.istIso, "ist_iso")}
                      className="text-zinc-400 hover:text-zinc-200 flex items-center gap-1"
                    >
                      {copiedKey === "ist_iso" ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3" />
                      )}
                      <span>Copy</span>
                    </button>
                  </div>
                  <div className="text-xs font-semibold text-zinc-300 truncate">
                    {timeDetails.istIso}
                  </div>
                </div>

                {/* 3. UTC ISO String */}
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-1">
                  <div className="flex items-center justify-between text-[10px] text-zinc-500 uppercase">
                    <span>UTC Timestamp (Z)</span>
                    <button
                      onClick={() => handleCopy(timeDetails.utcIso, "utc_iso")}
                      className="text-zinc-400 hover:text-zinc-200 flex items-center gap-1"
                    >
                      {copiedKey === "utc_iso" ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3" />
                      )}
                      <span>Copy</span>
                    </button>
                  </div>
                  <div className="text-xs text-zinc-300 truncate">{timeDetails.utcIso}</div>
                </div>

                {/* 4. Unix Seconds */}
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-1">
                  <div className="flex items-center justify-between text-[10px] text-zinc-500 uppercase">
                    <span>Unix Timestamp (Seconds)</span>
                    <button
                      onClick={() => handleCopy(timeDetails.unixSeconds.toString(), "unix_sec")}
                      className="text-zinc-400 hover:text-zinc-200 flex items-center gap-1"
                    >
                      {copiedKey === "unix_sec" ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3" />
                      )}
                      <span>Copy</span>
                    </button>
                  </div>
                  <div className="text-xs text-zinc-300 font-bold">
                    {timeDetails.unixSeconds}
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-4 bg-zinc-950 border border-zinc-800 rounded text-center text-xs text-zinc-500">
                Enter a valid date or Unix timestamp to convert.
              </div>
            )}
          </div>
        )}

        {/* TAB 2: CURRENCY & METRICS CALCULATOR */}
        {activeTab === "currency" && (
          <div className="space-y-4">
            {/* Exchange Rate Bar */}
            <div className="flex items-center justify-between p-2.5 bg-zinc-950 border border-zinc-800 rounded text-xs">
              <span className="text-zinc-400">USD to INR Exchange Rate:</span>
              <div className="flex items-center gap-1.5">
                <span className="text-zinc-500">1 USD = ₹</span>
                <input
                  type="number"
                  step="0.1"
                  value={usdRate}
                  onChange={(e) => setUsdRate(parseFloat(e.target.value) || 0)}
                  className="w-20 bg-zinc-900 border border-zinc-800 rounded px-2 py-0.5 text-xs text-zinc-100 font-bold text-right focus:outline-none focus:border-zinc-600"
                />
              </div>
            </div>

            {/* Currency Converter */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label className="text-xs text-zinc-400">Amount in USD ($)</label>
                <div className="relative">
                  <span className="absolute left-3 top-2.5 text-zinc-500 text-xs">$</span>
                  <input
                    type="number"
                    value={usdAmount}
                    onChange={(e) => handleUsdChange(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded pl-7 pr-3 py-2 text-xs text-zinc-100 font-bold focus:outline-none focus:border-zinc-600"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs text-zinc-400">Amount in INR (₹)</label>
                <div className="relative">
                  <span className="absolute left-3 top-2.5 text-zinc-500 text-xs">₹</span>
                  <input
                    type="number"
                    value={inrAmount}
                    onChange={(e) => handleInrChange(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded pl-7 pr-3 py-2 text-xs text-zinc-100 font-bold focus:outline-none focus:border-zinc-600"
                  />
                </div>
              </div>
            </div>

            {/* Campaign CPL / Cost Per Join Request Calculator */}
            <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-3">
              <div className="flex items-center gap-2 text-xs text-zinc-300 font-semibold border-b border-zinc-800 pb-2">
                <Calculator className="w-3.5 h-3.5 text-zinc-400" />
                <span>Campaign Cost Per Acquisition (CPA) Calculator</span>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="space-y-1">
                  <label className="text-[11px] text-zinc-400">Ad Spend (₹ INR)</label>
                  <input
                    type="number"
                    value={spendAmount}
                    onChange={(e) => setSpendAmount(e.target.value)}
                    className="w-full bg-zinc-900 border border-zinc-800 rounded px-2.5 py-1.5 text-xs text-zinc-100 font-bold focus:outline-none focus:border-zinc-600"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[11px] text-zinc-400">Leads / Join Requests</label>
                  <input
                    type="number"
                    value={leadsCount}
                    onChange={(e) => setLeadsCount(e.target.value)}
                    className="w-full bg-zinc-900 border border-zinc-800 rounded px-2.5 py-1.5 text-xs text-zinc-100 font-bold focus:outline-none focus:border-zinc-600"
                  />
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-zinc-800/80 text-xs">
                <span className="text-zinc-400">Cost Per Lead (CPL):</span>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-emerald-400">
                    ₹{costPerLeadINR}
                  </span>
                  <span className="text-[11px] text-zinc-500">
                    (${costPerLeadUSD} USD)
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Footer */}
        <div className="flex justify-end pt-2 border-t border-zinc-800">
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-100 text-xs rounded transition-colors font-medium"
          >
            Close Converter
          </button>
        </div>
      </div>
    </div>
  );
};

