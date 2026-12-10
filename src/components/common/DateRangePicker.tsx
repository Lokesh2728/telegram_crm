import React, { useState, useRef, useEffect, useMemo, useCallback } from "react";
import { createPortal } from "react-dom";
import {
  Calendar,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  X,
  Clock,
  Check,
} from "lucide-react";

export interface DateRangeValue {
  start: string | null; // Format: YYYY-MM-DD or YYYY-MM-DD HH:mm:ss
  end: string | null;
}

export interface DatePreset {
  label: string;
  getValue: () => [Date, Date];
}

export interface DateRangePickerProps {
  value?: DateRangeValue | string | null;
  onChange?: (val: DateRangeValue | string | null) => void;
  mode?: "single" | "range";
  range?: boolean;
  enableTime?: boolean;
  showTime?: boolean;
  showPresets?: boolean | null;
  presets?: DatePreset[];
  valueFormat?: "YYYY-MM-DD" | "YYYY-MM-DD HH:mm:ss" | "ISO";
  placeholder?: string;
  minDate?: Date | string | null;
  maxDate?: Date | string | null;
  disableFuture?: boolean;
  clearable?: boolean;
  placement?: "bottom" | "top";
  autoApply?: boolean;
  triggerClass?: string;
  className?: string;
  disabled?: boolean;
}

// ─── Native Date Helpers (Zero-dependency & High-performance) ─────────────────
function toDate(val: string | number | Date | null | undefined): Date | null {
  if (!val) return null;
  if (val instanceof Date) return isNaN(val.getTime()) ? null : new Date(val);
  const d = new Date(val);
  return isNaN(d.getTime()) ? null : d;
}

function startOfDay(d: Date): Date {
  const res = new Date(d);
  res.setHours(0, 0, 0, 0);
  return res;
}

function endOfDay(d: Date): Date {
  const res = new Date(d);
  res.setHours(23, 59, 59, 999);
  return res;
}

function isSameDay(d1: Date | null, d2: Date | null): boolean {
  if (!d1 || !d2) return false;
  return (
    d1.getFullYear() === d2.getFullYear() &&
    d1.getMonth() === d2.getMonth() &&
    d1.getDate() === d2.getDate()
  );
}

function isBetweenDays(d: Date, start: Date, end: Date): boolean {
  const t = startOfDay(d).getTime();
  const s = startOfDay(start).getTime();
  const e = startOfDay(end).getTime();
  return t > s && t < e;
}

function formatDateStr(d: Date | null, withTime = false): string {
  if (!d) return "";
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  if (!withTime) return `${year}-${month}-${day}`;
  const hours = String(d.getHours()).padStart(2, "0");
  const minutes = String(d.getMinutes()).padStart(2, "0");
  const seconds = String(d.getSeconds()).padStart(2, "0");
  return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`;
}

const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const MONTH_SHORT = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];
const WEEKDAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];

function formatDisplayDate(d: Date | null, includeTime = false): string {
  if (!d) return "";
  const mon = MONTH_SHORT[d.getMonth()];
  const day = d.getDate();
  const yr = d.getFullYear();
  if (!includeTime) return `${mon} ${day}, ${yr}`;
  const hh = String(d.getHours()).padStart(2, "0");
  const mm = String(d.getMinutes()).padStart(2, "0");
  return `${mon} ${day}, ${yr} ${hh}:${mm}`;
}

export const defaultAnalyticsPresets: DatePreset[] = [
  {
    label: "Today",
    getValue: () => [startOfDay(new Date()), endOfDay(new Date())],
  },
  {
    label: "Yesterday",
    getValue: () => {
      const y = new Date();
      y.setDate(y.getDate() - 1);
      return [startOfDay(y), endOfDay(y)];
    },
  },
  {
    label: "Last 7 Days",
    getValue: () => {
      const e = new Date();
      e.setDate(e.getDate() - 1);
      const s = new Date(e);
      s.setDate(s.getDate() - 6);
      return [startOfDay(s), endOfDay(e)];
    },
  },
  {
    label: "Last 14 Days",
    getValue: () => {
      const e = new Date();
      e.setDate(e.getDate() - 1);
      const s = new Date(e);
      s.setDate(s.getDate() - 13);
      return [startOfDay(s), endOfDay(e)];
    },
  },
  {
    label: "Last 30 Days",
    getValue: () => {
      const e = new Date();
      e.setDate(e.getDate() - 1);
      const s = new Date(e);
      s.setDate(s.getDate() - 29);
      return [startOfDay(s), endOfDay(e)];
    },
  },
  {
    label: "Last 90 Days",
    getValue: () => {
      const e = new Date();
      e.setDate(e.getDate() - 1);
      const s = new Date(e);
      s.setDate(s.getDate() - 89);
      return [startOfDay(s), endOfDay(e)];
    },
  },
  {
    label: "Month to Date",
    getValue: () => {
      const s = new Date();
      s.setDate(1);
      return [startOfDay(s), endOfDay(new Date())];
    },
  },
  {
    label: "Last Month",
    getValue: () => {
      const now = new Date();
      const s = new Date(now.getFullYear(), now.getMonth() - 1, 1);
      const e = new Date(now.getFullYear(), now.getMonth(), 0);
      return [startOfDay(s), endOfDay(e)];
    },
  },
  {
    label: "Quarter to Date",
    getValue: () => {
      const now = new Date();
      const qMonth = Math.floor(now.getMonth() / 3) * 3;
      const s = new Date(now.getFullYear(), qMonth, 1);
      return [startOfDay(s), endOfDay(now)];
    },
  },
  {
    label: "Year to Date",
    getValue: () => {
      const now = new Date();
      const s = new Date(now.getFullYear(), 0, 1);
      return [startOfDay(s), endOfDay(now)];
    },
  },
];

export const DateRangePicker: React.FC<DateRangePickerProps> = ({
  value = null,
  onChange,
  mode = "range",
  range = false,
  enableTime = false,
  showTime = false,
  showPresets = null,
  presets,
  placeholder,
  minDate = null,
  maxDate = null,
  disableFuture = true,
  clearable = true,
  placement = "bottom",
  autoApply = false,
  triggerClass = "",
  className = "",
  disabled = false,
}) => {
  const isRangeMode = range || mode === "range";
  const isTimeEnabled = enableTime || showTime;
  const effectiveShowPresets = showPresets !== null ? showPresets : isRangeMode;
  const activePresets = presets || defaultAnalyticsPresets;

  const [isOpen, setIsOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const [dropdownCoords, setDropdownCoords] = useState<{
    top?: number;
    bottom?: number;
    left: number;
    width?: number;
  }>({ left: 0 });

  // View Navigation
  const [viewYear, setViewYear] = useState(() => new Date().getFullYear());
  const [viewMonth, setViewMonth] = useState(() => new Date().getMonth());
  const [pickerView, setPickerView] = useState<"days" | "months" | "years">("days");

  // Selection Draft State
  const [tempStart, setTempStart] = useState<Date | null>(null);
  const [tempEnd, setTempEnd] = useState<Date | null>(null);
  const [hoverDate, setHoverDate] = useState<Date | null>(null);
  const [activePresetLabel, setActivePresetLabel] = useState<string | null>(null);

  // Time Selection State
  const [startTime, setStartTime] = useState({ hours: 0, minutes: 0 });
  const [endTime, setEndTime] = useState({ hours: 23, minutes: 59 });

  // Parse Initial / Model Value
  const parsedValue = useMemo(() => {
    if (!value) return { start: null, end: null };
    if (typeof value === "object" && ("start" in value || "end" in value)) {
      return {
        start: toDate(value.start),
        end: toDate(value.end),
      };
    }
    const single = toDate(value as string);
    return { start: single, end: single };
  }, [value]);

  // Sync state when opening
  const initFromModel = useCallback(() => {
    const { start, end } = parsedValue;
    setTempStart(start);
    setTempEnd(end);

    if (start) {
      setViewYear(start.getFullYear());
      setViewMonth(start.getMonth());
      setStartTime({ hours: start.getHours(), minutes: start.getMinutes() });
    } else {
      setViewYear(new Date().getFullYear());
      setViewMonth(new Date().getMonth());
    }

    if (end) {
      setEndTime({ hours: end.getHours(), minutes: end.getMinutes() });
    }

    // Match preset
    if (isRangeMode && start && end) {
      const match = activePresets.find((p) => {
        try {
          const [ps, pe] = p.getValue();
          return isSameDay(ps, start) && isSameDay(pe, end);
        } catch {
          return false;
        }
      });
      setActivePresetLabel(match ? match.label : null);
    } else {
      setActivePresetLabel(null);
    }
  }, [parsedValue, isRangeMode, activePresets]);

  // Viewport-aware Positioning
  const updatePosition = useCallback(() => {
    if (!triggerRef.current) return;
    const rect = triggerRef.current.getBoundingClientRect();
    const dropdownWidth = effectiveShowPresets ? 520 : 340;
    const dropdownHeight = effectiveShowPresets ? 430 : 380;

    let left = rect.left;
    if (rect.left + dropdownWidth > window.innerWidth - 16 || rect.right > window.innerWidth / 2) {
      left = rect.right - dropdownWidth;
    }
    left = Math.max(16, Math.min(left, window.innerWidth - dropdownWidth - 16));

    const spaceBelow = window.innerHeight - rect.bottom - 12;
    const spaceAbove = rect.top - 12;
    const shouldOpenTop = placement === "top" || (spaceBelow < dropdownHeight && spaceAbove > spaceBelow);

    if (shouldOpenTop) {
      setDropdownCoords({
        bottom: Math.max(6, window.innerHeight - rect.top + 6),
        left,
      });
    } else {
      setDropdownCoords({
        top: Math.max(6, rect.bottom + 6),
        left,
      });
    }
  }, [effectiveShowPresets, placement]);

  const toggleDropdown = () => {
    if (disabled) return;
    if (!isOpen) {
      initFromModel();
      setPickerView("days");
      updatePosition();
      setIsOpen(true);
    } else {
      setIsOpen(false);
    }
  };

  const closeDropdown = () => {
    setIsOpen(false);
    setHoverDate(null);
  };

  // Outside click & scroll listeners
  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (
        triggerRef.current &&
        !triggerRef.current.contains(event.target as Node) &&
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node)
      ) {
        closeDropdown();
      }
    }

    function handleResizeOrScroll() {
      if (isOpen) updatePosition();
    }

    if (isOpen) {
      document.addEventListener("mousedown", handleOutsideClick);
      window.addEventListener("scroll", handleResizeOrScroll, true);
      window.addEventListener("resize", handleResizeOrScroll);
    }
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      window.removeEventListener("scroll", handleResizeOrScroll, true);
      window.removeEventListener("resize", handleResizeOrScroll);
    };
  }, [isOpen, updatePosition]);

  // Format Display Label
  const displayLabel = useMemo(() => {
    const { start, end } = parsedValue;
    if (!start) {
      if (placeholder) return placeholder;
      return isRangeMode ? "Select date range" : "Select date";
    }

    if (!isRangeMode || !end) {
      return formatDisplayDate(start, isTimeEnabled);
    }

    if (isSameDay(start, end) && !isTimeEnabled) {
      const today = new Date();
      const yesterday = new Date();
      yesterday.setDate(yesterday.getDate() - 1);
      if (isSameDay(start, today)) return "Today";
      if (isSameDay(start, yesterday)) return "Yesterday";
      return formatDisplayDate(start);
    }

    // Match preset name
    const match = activePresets.find((p) => {
      try {
        const [ps, pe] = p.getValue();
        return isSameDay(ps, start) && isSameDay(pe, end);
      } catch {
        return false;
      }
    });

    if (match) {
      return `${match.label} (${MONTH_SHORT[start.getMonth()]} ${start.getDate()} - ${MONTH_SHORT[end.getMonth()]} ${end.getDate()})`;
    }

    if (start.getFullYear() === end.getFullYear()) {
      return `${MONTH_SHORT[start.getMonth()]} ${start.getDate()} - ${MONTH_SHORT[end.getMonth()]} ${end.getDate()}, ${start.getFullYear()}`;
    }

    return `${formatDisplayDate(start)} - ${formatDisplayDate(end)}`;
  }, [parsedValue, placeholder, isRangeMode, isTimeEnabled, activePresets]);

  // Restriction Checks
  const isDateDisabled = useCallback(
    (d: Date): boolean => {
      if (disableFuture) {
        const now = startOfDay(new Date());
        if (startOfDay(d).getTime() > now.getTime()) return true;
      }
      if (minDate) {
        const minD = toDate(minDate);
        if (minD && startOfDay(d).getTime() < startOfDay(minD).getTime()) return true;
      }
      if (maxDate) {
        const maxD = toDate(maxDate);
        if (maxD && startOfDay(d).getTime() > startOfDay(maxD).getTime()) return true;
      }
      return false;
    },
    [disableFuture, minDate, maxDate]
  );

  // Calendar Days Calculation
  const calendarCells = useMemo(() => {
    const cells: Array<{
      date: Date;
      dayNumber: number;
      isCurrentMonth: boolean;
      isToday: boolean;
      isDisabled: boolean;
      isSelectedStart: boolean;
      isSelectedEnd: boolean;
      isInRange: boolean;
      isInHoverRange: boolean;
    }> = [];

    const firstDayOfMonth = new Date(viewYear, viewMonth, 1);
    const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
    const startWeekDay = firstDayOfMonth.getDay(); // 0 = Sun

    // Previous Month Days
    const prevMonthDays = new Date(viewYear, viewMonth, 0).getDate();
    for (let i = startWeekDay - 1; i >= 0; i--) {
      const d = new Date(viewYear, viewMonth - 1, prevMonthDays - i);
      cells.push(createCell(d, false));
    }

    // Current Month Days
    for (let i = 1; i <= daysInMonth; i++) {
      const d = new Date(viewYear, viewMonth, i);
      cells.push(createCell(d, true));
    }

    // Next Month Days to fill grid
    const totalSlots = cells.length > 35 ? 42 : 35;
    const remaining = totalSlots - cells.length;
    for (let i = 1; i <= remaining; i++) {
      const d = new Date(viewYear, viewMonth + 1, i);
      cells.push(createCell(d, false));
    }

    return cells;

    function createCell(d: Date, isCurrentMonth: boolean) {
      const today = new Date();
      const isToday = isSameDay(d, today);
      const isDisabled = isDateDisabled(d);
      const isSelectedStart = tempStart ? isSameDay(d, tempStart) : false;
      const isSelectedEnd = tempEnd ? isSameDay(d, tempEnd) : false;

      let isInRange = false;
      if (isRangeMode && tempStart && tempEnd) {
        isInRange = isBetweenDays(d, tempStart, tempEnd);
      }

      let isInHoverRange = false;
      if (isRangeMode && tempStart && !tempEnd && hoverDate) {
        if (hoverDate.getTime() > tempStart.getTime()) {
          isInHoverRange = isBetweenDays(d, tempStart, hoverDate);
        }
      }

      return {
        date: d,
        dayNumber: d.getDate(),
        isCurrentMonth,
        isToday,
        isDisabled,
        isSelectedStart,
        isSelectedEnd,
        isInRange,
        isInHoverRange,
      };
    }
  }, [viewYear, viewMonth, isDateDisabled, tempStart, tempEnd, hoverDate, isRangeMode]);

  // Selection actions
  const selectDate = (d: Date) => {
    if (isDateDisabled(d)) return;
    setActivePresetLabel(null);

    if (!isRangeMode) {
      setTempStart(d);
      setTempEnd(d);
      if (autoApply && !isTimeEnabled) {
        applyCommit(d, d);
      }
      return;
    }

    // Range mode logic
    if (!tempStart || (tempStart && tempEnd)) {
      setTempStart(d);
      setTempEnd(null);
    } else if (tempStart && !tempEnd) {
      if (startOfDay(d).getTime() < startOfDay(tempStart).getTime()) {
        setTempStart(d);
        setTempEnd(null);
      } else {
        setTempEnd(d);
        if (autoApply && !isTimeEnabled) {
          applyCommit(tempStart, d);
        }
      }
    }
  };

  const applyPreset = (preset: DatePreset) => {
    setActivePresetLabel(preset.label);
    const [s, e] = preset.getValue();
    setTempStart(s);
    setTempEnd(e);
    setViewYear(s.getFullYear());
    setViewMonth(s.getMonth());

    if (autoApply && !isTimeEnabled) {
      applyCommit(s, e);
    }
  };

  const applyCommit = (startD: Date | null, endD: Date | null) => {
    if (!startD) return;
    const finalStart = new Date(startD);
    const finalEnd = endD ? new Date(endD) : new Date(startD);

    if (isTimeEnabled) {
      finalStart.setHours(startTime.hours, startTime.minutes, 0, 0);
      finalEnd.setHours(endTime.hours, endTime.minutes, 59, 999);
    } else {
      finalStart.setHours(0, 0, 0, 0);
      finalEnd.setHours(23, 59, 59, 999);
    }

    if (!isRangeMode) {
      const formatted = formatDateStr(finalStart, isTimeEnabled);
      onChange?.(formatted);
    } else {
      onChange?.({
        start: formatDateStr(finalStart, isTimeEnabled),
        end: formatDateStr(finalEnd, isTimeEnabled),
      });
    }
    closeDropdown();
  };

  const handleApply = () => {
    if (!tempStart) return;
    applyCommit(tempStart, tempEnd || tempStart);
  };

  const handleClear = (e: React.MouseEvent) => {
    e.stopPropagation();
    setTempStart(null);
    setTempEnd(null);
    setActivePresetLabel(null);
    onChange?.(null);
  };

  // Header Nav
  const prevMonth = () => {
    if (pickerView === "years") {
      setViewYear((y) => y - 12);
      return;
    }
    if (viewMonth === 0) {
      setViewMonth(11);
      setViewYear((y) => y - 1);
    } else {
      setViewMonth((m) => m - 1);
    }
  };

  const nextMonth = () => {
    if (pickerView === "years") {
      setViewYear((y) => y + 12);
      return;
    }
    if (viewMonth === 11) {
      setViewMonth(0);
      setViewYear((y) => y + 1);
    } else {
      setViewMonth((m) => m + 1);
    }
  };

  const togglePickerView = () => {
    if (pickerView === "days") setPickerView("months");
    else if (pickerView === "months") setPickerView("years");
    else setPickerView("days");
  };

  const yearRange = useMemo(() => {
    const list: number[] = [];
    for (let i = viewYear - 12; i <= viewYear + 12; i++) {
      list.push(i);
    }
    return list;
  }, [viewYear]);

  // Draft summary text
  const draftSummary = useMemo(() => {
    if (!tempStart) return "No date selected";
    if (!isRangeMode) return formatDisplayDate(tempStart, isTimeEnabled);
    if (!tempEnd) return `${formatDisplayDate(tempStart)} - Select end date`;
    return `${formatDisplayDate(tempStart)} - ${formatDisplayDate(tempEnd)}`;
  }, [tempStart, tempEnd, isRangeMode, isTimeEnabled]);

  const hasValue = Boolean(parsedValue.start);

  return (
    <div className={`relative inline-block w-full min-w-0 ${className}`}>
      {/* Trigger Button */}
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        onClick={toggleDropdown}
        className={`flex items-center justify-between w-full min-w-0 px-3 py-1.5 text-xs font-mono rounded bg-zinc-900 hover:bg-zinc-800/80 border border-zinc-800 hover:border-zinc-700 text-zinc-200 transition-colors focus:outline-none select-none disabled:opacity-50 disabled:cursor-not-allowed ${triggerClass}`}
      >
        <div className="flex items-center gap-2 truncate min-w-0">
          <Calendar className="w-3.5 h-3.5 shrink-0 text-zinc-400" />
          <span className={`truncate ${!hasValue ? "text-zinc-500" : "text-zinc-200 font-medium"}`}>
            {displayLabel}
          </span>
        </div>

        <div className="flex items-center gap-1.5 shrink-0 ml-2">
          {clearable && hasValue && !disabled && (
            <span
              onClick={handleClear}
              className="p-0.5 rounded text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors cursor-pointer"
              title="Clear date"
            >
              <X className="w-3 h-3" />
            </span>
          )}
          <ChevronDown
            className={`w-3.5 h-3.5 text-zinc-500 transition-transform duration-200 ${
              isOpen ? "rotate-180" : ""
            }`}
          />
        </div>
      </button>

      {/* Popover Dropdown via Portal */}
      {isOpen &&
        createPortal(
          <div
            ref={dropdownRef}
            style={{
              position: "fixed",
              top: dropdownCoords.top !== undefined ? `${dropdownCoords.top}px` : undefined,
              bottom: dropdownCoords.bottom !== undefined ? `${dropdownCoords.bottom}px` : undefined,
              left: `${dropdownCoords.left}px`,
              zIndex: 9999,
              maxHeight: "calc(100vh - 24px)",
            }}
            className="flex flex-col rounded-lg overflow-hidden border border-zinc-800 bg-zinc-950 shadow-2xl font-mono text-xs select-none animate-in fade-in zoom-in-95 duration-150"
          >
            <div className="flex flex-col sm:flex-row">
              {/* Left Presets Sidebar */}
              {effectiveShowPresets && (
                <div className="w-full sm:w-44 border-b sm:border-b-0 sm:border-r border-zinc-800 flex flex-col shrink-0 bg-zinc-900/40">
                  <div className="p-2 space-y-0.5 max-h-72 sm:max-h-80 overflow-y-auto">
                    {activePresets.map((preset) => {
                      const isActive = activePresetLabel === preset.label;
                      return (
                        <button
                          key={preset.label}
                          type="button"
                          onClick={() => applyPreset(preset)}
                          className={`w-full text-left px-2.5 py-1.5 text-xs rounded transition-colors flex items-center justify-between cursor-pointer ${
                            isActive
                              ? "bg-zinc-800 text-zinc-100 font-semibold"
                              : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                          }`}
                        >
                          <span className="truncate">{preset.label}</span>
                          {isActive && <Check className="w-3.5 h-3.5 text-zinc-100 shrink-0 ml-1" />}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Main Calendar Area */}
              <div className="p-4 flex flex-col gap-3 min-w-[290px] sm:min-w-[320px]">
                {/* Header Controls */}
                <div className="flex items-center justify-between px-1">
                  <button
                    type="button"
                    onClick={prevMonth}
                    className="w-7 h-7 flex items-center justify-center rounded hover:bg-zinc-900 text-zinc-400 hover:text-zinc-200 transition-colors"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>

                  <button
                    type="button"
                    onClick={togglePickerView}
                    className="text-xs font-semibold text-zinc-200 hover:text-zinc-100 transition-colors px-2 py-1 rounded hover:bg-zinc-900 flex items-center gap-1"
                  >
                    <span>
                      {pickerView === "years"
                        ? `${viewYear - 6} - ${viewYear + 5}`
                        : pickerView === "months"
                        ? `${viewYear}`
                        : `${MONTH_NAMES[viewMonth]} ${viewYear}`}
                    </span>
                    <ChevronDown className="w-3.5 h-3.5 text-zinc-500" />
                  </button>

                  <button
                    type="button"
                    onClick={nextMonth}
                    className="w-7 h-7 flex items-center justify-center rounded hover:bg-zinc-900 text-zinc-400 hover:text-zinc-200 transition-colors"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>

                {/* View: Days */}
                {pickerView === "days" && (
                  <div className="space-y-1.5">
                    {/* Weekday Labels */}
                    <div className="grid grid-cols-7 gap-1 text-center">
                      {WEEKDAYS.map((day) => (
                        <span key={day} className="text-[10px] font-semibold text-zinc-500 uppercase py-0.5">
                          {day}
                        </span>
                      ))}
                    </div>

                    {/* Days Grid */}
                    <div className="grid grid-cols-7 gap-y-1 gap-x-0 text-center">
                      {calendarCells.map((cell, idx) => {
                        let btnClass =
                          "w-8 h-8 flex items-center justify-center text-xs transition-all relative select-none cursor-pointer ";

                        if (cell.isDisabled) {
                          btnClass += "opacity-30 cursor-not-allowed text-zinc-600";
                        } else if (cell.isSelectedStart && cell.isSelectedEnd) {
                          btnClass += "rounded bg-zinc-100 text-zinc-950 font-bold z-10 shadow";
                        } else if (cell.isSelectedStart) {
                          btnClass +=
                            isRangeMode && tempEnd
                              ? "rounded-l bg-zinc-100 text-zinc-950 font-bold z-10 shadow"
                              : "rounded bg-zinc-100 text-zinc-950 font-bold z-10 shadow";
                        } else if (cell.isSelectedEnd) {
                          btnClass += "rounded-r bg-zinc-100 text-zinc-950 font-bold z-10 shadow";
                        } else if (cell.isInRange) {
                          btnClass += "bg-zinc-800 text-zinc-100 font-medium rounded-none";
                        } else if (cell.isInHoverRange) {
                          btnClass +=
                            "bg-zinc-800/60 text-zinc-200 font-normal rounded-none border-y border-dashed border-zinc-700";
                        } else if (!cell.isCurrentMonth) {
                          btnClass += "text-zinc-600 hover:text-zinc-400 hover:bg-zinc-900 hover:rounded";
                        } else {
                          btnClass += "text-zinc-300 hover:bg-zinc-900 hover:rounded font-medium";
                        }

                        return (
                          <div
                            key={idx}
                            className="relative py-0.5 flex items-center justify-center"
                            onMouseEnter={() => {
                              if (isRangeMode && tempStart && !tempEnd && !cell.isDisabled) {
                                setHoverDate(cell.date);
                              }
                            }}
                            onMouseLeave={() => setHoverDate(null)}
                          >
                            <button
                              type="button"
                              disabled={cell.isDisabled}
                              onClick={() => selectDate(cell.date)}
                              className={btnClass}
                            >
                              <span>{cell.dayNumber}</span>
                              {cell.isToday && !cell.isSelectedStart && !cell.isSelectedEnd && (
                                <span className="absolute bottom-1 left-1/2 -translate-x-1/2 w-1 h-1 rounded-full bg-zinc-400" />
                              )}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* View: Months */}
                {pickerView === "months" && (
                  <div className="grid grid-cols-3 gap-2 py-2">
                    {MONTH_NAMES.map((name, idx) => (
                      <button
                        key={name}
                        type="button"
                        onClick={() => {
                          setViewMonth(idx);
                          setPickerView("days");
                        }}
                        className={`py-2 px-3 text-xs rounded transition-colors ${
                          viewMonth === idx
                            ? "bg-zinc-100 text-zinc-950 font-semibold"
                            : "text-zinc-300 hover:bg-zinc-900 hover:text-zinc-100"
                        }`}
                      >
                        {name}
                      </button>
                    ))}
                  </div>
                )}

                {/* View: Years */}
                {pickerView === "years" && (
                  <div className="grid grid-cols-3 gap-2 max-h-56 overflow-y-auto p-1">
                    {yearRange.map((yr) => (
                      <button
                        key={yr}
                        type="button"
                        onClick={() => {
                          setViewYear(yr);
                          setPickerView("months");
                        }}
                        className={`py-2 px-3 text-xs rounded transition-colors ${
                          viewYear === yr
                            ? "bg-zinc-100 text-zinc-950 font-semibold"
                            : "text-zinc-300 hover:bg-zinc-900 hover:text-zinc-100"
                        }`}
                      >
                        {yr}
                      </button>
                    ))}
                  </div>
                )}

                {/* Optional Time Picker */}
                {isTimeEnabled && pickerView === "days" && (
                  <div className="pt-3 border-t border-zinc-800 flex flex-col gap-2">
                    <div className="flex items-center justify-between text-xs text-zinc-400">
                      <span className="flex items-center gap-1.5">
                        <Clock className="w-3.5 h-3.5" />
                        <span>{isRangeMode ? "Time Range (24h)" : "Select Time (24h)"}</span>
                      </span>
                    </div>

                    <div className="flex items-center gap-3 text-xs">
                      <div className="flex items-center gap-1">
                        {isRangeMode && <span className="text-zinc-500 text-[11px] w-10">Start:</span>}
                        <input
                          type="number"
                          min={0}
                          max={23}
                          value={startTime.hours}
                          onChange={(e) =>
                            setStartTime((t) => ({ ...t, hours: Math.max(0, Math.min(23, Number(e.target.value))) }))
                          }
                          className="w-10 px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-center text-zinc-200 outline-none focus:border-zinc-600"
                        />
                        <span className="font-bold text-zinc-500">:</span>
                        <input
                          type="number"
                          min={0}
                          max={59}
                          value={startTime.minutes}
                          onChange={(e) =>
                            setStartTime((t) => ({ ...t, minutes: Math.max(0, Math.min(59, Number(e.target.value))) }))
                          }
                          className="w-10 px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-center text-zinc-200 outline-none focus:border-zinc-600"
                        />
                      </div>

                      {isRangeMode && (
                        <div className="flex items-center gap-1">
                          <span className="text-zinc-500 text-[11px] w-8">End:</span>
                          <input
                            type="number"
                            min={0}
                            max={23}
                            value={endTime.hours}
                            onChange={(e) =>
                              setEndTime((t) => ({ ...t, hours: Math.max(0, Math.min(23, Number(e.target.value))) }))
                            }
                            className="w-10 px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-center text-zinc-200 outline-none focus:border-zinc-600"
                          />
                          <span className="font-bold text-zinc-500">:</span>
                          <input
                            type="number"
                            min={0}
                            max={59}
                            value={endTime.minutes}
                            onChange={(e) =>
                              setEndTime((t) => ({ ...t, minutes: Math.max(0, Math.min(59, Number(e.target.value))) }))
                            }
                            className="w-10 px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-center text-zinc-200 outline-none focus:border-zinc-600"
                          />
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Footer Summary & Action Bar */}
            <div className="px-3.5 py-2.5 bg-zinc-900/80 border-t border-zinc-800 flex items-center justify-between text-xs">
              <span className="text-zinc-400 truncate mr-2 text-[11px]">{draftSummary}</span>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={closeDropdown}
                  className="px-2.5 py-1 rounded border border-zinc-800 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleApply}
                  disabled={!tempStart || (isRangeMode && !tempEnd)}
                  className="px-3 py-1 rounded bg-zinc-100 text-zinc-950 font-semibold hover:bg-zinc-200 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  Apply
                </button>
              </div>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
};
