/**
 * Indian Standard Time (IST) Date & Time Utilities
 * TimeZone: Asia/Kolkata (UTC +05:30)
 */

export const IST_TIMEZONE = "Asia/Kolkata";
export const IST_OFFSET_MINUTES = 330; // +5 hours 30 mins

/**
 * Format any date/timestamp into human-readable IST string.
 * Example: "25 Nov 2026, 12:45:10 PM IST"
 */
export function formatIST(
  dateInput: string | number | Date | null | undefined,
  includeSeconds = true
): string {
  if (!dateInput) return "—";
  const date = parseToDate(dateInput);
  if (!date || isNaN(date.getTime())) return "—";

  try {
    return (
      new Intl.DateTimeFormat("en-IN", {
        timeZone: IST_TIMEZONE,
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: includeSeconds ? "2-digit" : undefined,
        hour12: true,
      }).format(date) + " IST"
    );
  } catch {
    return date.toLocaleString();
  }
}

/**
 * Format only the date portion in IST.
 * Example: "25 Nov 2026 IST"
 */
export function formatISTDate(
  dateInput: string | number | Date | null | undefined
): string {
  if (!dateInput) return "—";
  const date = parseToDate(dateInput);
  if (!date || isNaN(date.getTime())) return "—";

  try {
    return (
      new Intl.DateTimeFormat("en-IN", {
        timeZone: IST_TIMEZONE,
        day: "2-digit",
        month: "short",
        year: "numeric",
      }).format(date) + " IST"
    );
  } catch {
    return date.toLocaleDateString();
  }
}

/**
 * Format only the time portion in IST.
 * Example: "12:45:10 PM IST"
 */
export function formatISTTime(
  dateInput: string | number | Date | null | undefined,
  includeSeconds = true
): string {
  if (!dateInput) return "—";
  const date = parseToDate(dateInput);
  if (!date || isNaN(date.getTime())) return "—";

  try {
    return (
      new Intl.DateTimeFormat("en-IN", {
        timeZone: IST_TIMEZONE,
        hour: "2-digit",
        minute: "2-digit",
        second: includeSeconds ? "2-digit" : undefined,
        hour12: true,
      }).format(date) + " IST"
    );
  } catch {
    return date.toLocaleTimeString();
  }
}

/**
 * Get current live IST string
 */
export function getCurrentISTTime(): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST_TIMEZONE,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
  }).format(new Date());
}

/**
 * Parse inputs (ISO string, unix seconds, unix milliseconds, Date) safely
 */
export function parseToDate(input: string | number | Date): Date | null {
  if (input instanceof Date) return input;
  if (typeof input === "number") {
    // If input is in seconds (< 1e11), convert to milliseconds
    return new Date(input < 1e11 ? input * 1000 : input);
  }
  if (typeof input === "string") {
    let trimmed = input.trim();
    if (!trimmed) return null;
    // Check if numeric string timestamp
    if (/^\d+$/.test(trimmed)) {
      const num = Number(trimmed);
      return new Date(num < 1e11 ? num * 1000 : num);
    }
    // Normalize format: replace space with T if needed (e.g. "2026-11-25 06:55:35" -> "2026-11-25T06:55:35")
    if (trimmed.includes(" ") && !trimmed.includes("T")) {
      trimmed = trimmed.replace(" ", "T");
    }
    // Crucial: All database and MTProto timestamps are recorded in UTC.
    // If the timestamp string has no timezone offset (no 'Z' and no '+/-HH:MM'),
    // append 'Z' so JavaScript interprets it as UTC, converting accurately to IST (+05:30).
    if (!trimmed.endsWith("Z") && !/[+-]\d{2}(:?\d{2})?$/.test(trimmed)) {
      trimmed = trimmed + "Z";
    }
    return new Date(trimmed);
  }
  return null;
}

/**
 * Convert UTC date/timestamp to IST details object
 */
export function convertToISTDetails(input: string | number | Date) {
  const date = parseToDate(input);
  if (!date || isNaN(date.getTime())) return null;

  const istFormatted = formatIST(date, true);
  const istDateOnly = formatISTDate(date);
  const istTimeOnly = formatISTTime(date, true);
  const unixSeconds = Math.floor(date.getTime() / 1000);
  const unixMs = date.getTime();
  const utcIso = date.toISOString();

  // Construct standard IST ISO offset string (e.g. 2026-11-25T12:45:00+05:30)
  const istTimeMs = date.getTime() + IST_OFFSET_MINUTES * 60 * 1000;
  const istOffsetDate = new Date(istTimeMs);
  const istIso = istOffsetDate.toISOString().replace("Z", "+05:30");

  return {
    rawDate: date,
    unixSeconds,
    unixMs,
    utcIso,
    istIso,
    istFormatted,
    istDateOnly,
    istTimeOnly,
  };
}

