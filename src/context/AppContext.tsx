import React, { createContext, useContext, useState, useEffect, useCallback, useMemo } from "react";
import { fetchApi } from "../lib/api";
import type { ChannelItem, TelegramAccountStatus } from "../types/api";

export type NavView =
  | "dashboard"
  | "dashboard_v2"
  | "requests"
  | "channels"
  | "posts"
  | "meta_ads"
  | "playground"
  | "crm"
  | "automation"
  | "settings";

export interface ToastMessage {
  id: string;
  message: string;
  type: "info" | "success" | "error";
}

interface AppContextType {
  // Navigation
  activeView: NavView;
  setActiveView: (view: NavView) => void;

  // Telegram Account
  account: TelegramAccountStatus | null;
  loadingAccount: boolean;
  refreshAccount: () => Promise<void>;

  // Channels
  channels: ChannelItem[];
  selectedChannelId: number | null;
  selectedChannel: ChannelItem | null;
  setSelectedChannelId: (id: number | null) => void;
  loadingChannels: boolean;
  refreshChannels: () => Promise<void>;

  // Rate-limit state
  floodWaitSeconds: number;
  setFloodWaitSeconds: (sec: number) => void;

  // Notifications
  toasts: ToastMessage[];
  showToast: (message: string, type?: "info" | "success" | "error") => void;
  dismissToast: (id: string) => void;

  // Bulk refresh
  refreshAll: () => Promise<void>;

  // Theme
  theme: "dark" | "light";
  toggleTheme: () => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activeView, setActiveView] = useState<NavView>(() => {
    return (localStorage.getItem("tg_crm_active_view") as NavView) || "dashboard";
  });

  const [account, setAccount] = useState<TelegramAccountStatus | null>(null);
  const [loadingAccount, setLoadingAccount] = useState<boolean>(true);

  const [channels, setChannels] = useState<ChannelItem[]>([]);
  const [selectedChannelId, setSelectedChannelIdState] = useState<number | null>(() => {
    const saved = localStorage.getItem("tg_crm_channel_id");
    if (saved === "all" || saved === "global" || saved === "") return null;
    return saved ? Number(saved) : null;
  });
  const [loadingChannels, setLoadingChannels] = useState<boolean>(true);

  const [floodWaitSeconds, setFloodWaitSeconds] = useState<number>(0);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  // Synchronize view state with localStorage
  const handleSetActiveView = useCallback((view: NavView) => {
    setActiveView(view);
    localStorage.setItem("tg_crm_active_view", view);
  }, []);

  // Synchronize selected channel (null = Global / All Channels)
  const setSelectedChannelId = useCallback((id: number | null) => {
    setSelectedChannelIdState(id);
    if (id !== null) {
      localStorage.setItem("tg_crm_channel_id", String(id));
    } else {
      localStorage.setItem("tg_crm_channel_id", "all");
    }
  }, []);

  // Toast actions
  const showToast = useCallback((message: string, type: "info" | "success" | "error" = "info") => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  // Fetch Account
  const refreshAccount = useCallback(async () => {
    try {
      setLoadingAccount(true);
      const res = await fetchApi<TelegramAccountStatus>("/telegram/status");
      setAccount(res);
    } catch (err: any) {
      console.warn("Failed to load Telegram account status:", err?.message);
    } finally {
      setLoadingAccount(false);
    }
  }, []);

  // Fetch Channels
  const refreshChannels = useCallback(async () => {
    try {
      setLoadingChannels(true);
      const res = await fetchApi<any>("/channels");
      const items: ChannelItem[] = Array.isArray(res) ? res : res?.items || [];
      setChannels(items);
      // Only reset channel if a specific channel ID was selected and it no longer exists
      if (items.length > 0 && selectedChannelId !== null) {
        if (!items.some((c) => c.id === selectedChannelId)) {
          setSelectedChannelId(items[0].id);
        }
      }
    } catch (err: any) {
      console.warn("Failed to load channels:", err?.message);
    } finally {
      setLoadingChannels(false);
    }
  }, [selectedChannelId, setSelectedChannelId]);

  const refreshAll = useCallback(async () => {
    await Promise.allSettled([refreshAccount(), refreshChannels()]);
  }, [refreshAccount, refreshChannels]);

  // Initial load
  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // Flood-wait global listener & countdown timer
  useEffect(() => {
    const onFloodWait = (e: any) => {
      const msg = e.detail?.message || "Telegram Rate Limit in effect";
      const match = msg.match(/(\d+)\s*seconds?/i);
      const secs = match ? parseInt(match[1], 10) : 30;
      setFloodWaitSeconds(secs);
      showToast(`Telegram Flood Wait: cooling down for ${secs}s`, "error");
    };

    window.addEventListener("telegram_flood_wait", onFloodWait);
    return () => window.removeEventListener("telegram_flood_wait", onFloodWait);
  }, [showToast]);

  useEffect(() => {
    if (floodWaitSeconds <= 0) return;
    const interval = setInterval(() => {
      setFloodWaitSeconds((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(interval);
  }, [floodWaitSeconds]);

  const selectedChannel = useMemo(() => {
    if (selectedChannelId === null) return null;
    return channels.find((c) => c.id === selectedChannelId) || null;
  }, [channels, selectedChannelId]);

  const [theme, setTheme] = useState<"dark" | "light">(() => {
    try {
      const saved = localStorage.getItem("tg_crm_theme");
      return saved === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "light") {
      root.classList.remove("dark");
      root.classList.add("light");
    } else {
      root.classList.remove("light");
      root.classList.add("dark");
    }
    try {
      localStorage.setItem("tg_crm_theme", theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  return (
    <AppContext.Provider
      value={{
        activeView,
        setActiveView: handleSetActiveView,
        account,
        loadingAccount,
        refreshAccount,
        channels,
        selectedChannelId,
        selectedChannel,
        setSelectedChannelId,
        loadingChannels,
        refreshChannels,
        floodWaitSeconds,
        setFloodWaitSeconds,
        toasts,
        showToast,
        dismissToast,
        refreshAll,
        theme,
        toggleTheme,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = (): AppContextType => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error("useApp must be used within an AppProvider");
  }
  return context;
};
