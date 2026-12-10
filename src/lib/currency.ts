const CURRENCY_SYMBOLS: Record<string, string> = {
  INR: "₹",
  USD: "$",
  EUR: "€",
  GBP: "£",
  AED: "AED ",
  SGD: "S$",
};

export function getCurrencySymbol(currency?: string | null): string {
  const code = (currency || "USD").toUpperCase();
  return CURRENCY_SYMBOLS[code] || `${code} `;
}

export function formatCurrency(amount: number, currency?: string | null, decimals = 2): string {
  const sym = getCurrencySymbol(currency);
  const val = Number.isFinite(amount) ? amount : 0;
  return `${sym}${val.toFixed(decimals)}`;
}
