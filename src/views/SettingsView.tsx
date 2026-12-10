import React, { useState, useEffect, useCallback } from "react";
import {
  ShieldCheck,
  RefreshCw,
  Phone,
  User,
  Database,
  Lock,
  CheckCircle2,
  Server,
  Plus,
  Trash2,
  LogOut,
  Power,
  X,
  KeyRound,
  ArrowRight,
  ShieldAlert,
  LogIn,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi, deleteApi } from "../lib/api";
import { formatISTDate } from "../lib/dateUtils";
import type { TelegramAccountListItem } from "../types/api";

export const SettingsView: React.FC = () => {
  const { account, refreshAccount, refreshChannels, showToast } = useApp();

  // Accounts list state
  const [accounts, setAccounts] = useState<TelegramAccountListItem[]>([]);
  const [loadingAccounts, setLoadingAccounts] = useState(false);
  const [switchingAccountId, setSwitchingAccountId] = useState<number | null>(null);

  // Verification & Disconnect state
  const [reconnecting, setReconnecting] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);

  // Connect / Change Number Modal State
  const [showLoginModal, setShowLoginModal] = useState(false);
  const [loginStep, setLoginStep] = useState<"phone" | "otp" | "2fa">("phone");
  const [inputPhone, setInputPhone] = useState("");
  const [inputOtp, setInputOtp] = useState("");
  const [inputPassword, setInputPassword] = useState("");
  const [processingAuth, setProcessingAuth] = useState(false);
  const [deliveryType, setDeliveryType] = useState("app");

  const [dbName, setDbName] = useState<string>(".env DB");

  // Load all registered accounts
  const loadAccounts = useCallback(async () => {
    setLoadingAccounts(true);
    try {
      const data = await fetchApi<TelegramAccountListItem[]>("/telegram/accounts");
      setAccounts(Array.isArray(data) ? data : []);
    } catch (err: any) {
      console.warn("Failed to load accounts list:", err?.message);
    } finally {
      setLoadingAccounts(false);
    }
  }, []);

  useEffect(() => {
    loadAccounts();
    fetch("/api/v1/health")
      .then((r) => r.json())
      .then((d) => {
        if (d?.database_name) setDbName(d.database_name);
      })
      .catch(() => {});
  }, [loadAccounts]);

  // Verify / Reconnect active session
  const handleReconnect = async () => {
    setReconnecting(true);
    try {
      await refreshAccount();
      await loadAccounts();
      showToast("Telegram MTProto session verified", "success");
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to verify session", "error");
    } finally {
      setReconnecting(false);
    }
  };

  // Disconnect session (temporary or logout)
  const handleDisconnect = async (deleteSession: boolean) => {
    setDisconnecting(true);
    try {
      await postApi("/telegram/disconnect", { delete_session: deleteSession });
      showToast(
        deleteSession
          ? "Session deleted and account logged out"
          : "Session disconnected safely",
        "info"
      );
      await refreshAccount();
      await loadAccounts();
      await refreshChannels();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Disconnect failed", "error");
    } finally {
      setDisconnecting(false);
    }
  };

  // Switch Active Account
  const handleSwitchAccount = async (acc: TelegramAccountListItem) => {
    if (acc.auth_status === "logged_out" || acc.auth_status === "unauthenticated") {
      // Prompt user to log in with this number
      setInputPhone(acc.phone_number);
      setLoginStep("phone");
      setShowLoginModal(true);
      return;
    }

    setSwitchingAccountId(acc.id);
    try {
      await postApi(`/telegram/accounts/${acc.id}/activate`);
      showToast("Active account switched successfully", "success");
      await refreshAccount();
      await loadAccounts();
      await refreshChannels();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to switch account", "error");
    } finally {
      setSwitchingAccountId(null);
    }
  };

  // Delete an account
  const handleDeleteAccount = async (accId: number) => {
    if (!window.confirm("Are you sure you want to permanently delete this account session?")) {
      return;
    }
    try {
      await deleteApi(`/telegram/accounts/${accId}`);
      showToast("Account removed successfully", "success");
      await loadAccounts();
      await refreshAccount();
      await refreshChannels();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to delete account", "error");
    }
  };

  // Step 1: Send Login Code
  const handleSendCode = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanPhone = inputPhone.trim();
    if (!cleanPhone || cleanPhone.length < 8) {
      showToast("Please enter a valid international phone number (e.g. +918770286252)", "error");
      return;
    }

    setProcessingAuth(true);
    try {
      const res = await postApi<any>("/telegram/login", { phone_number: cleanPhone });
      setDeliveryType(res.delivery_type || "app");
      setLoginStep("otp");
      showToast(`Verification code sent via ${res.delivery_type || "Telegram app"}`, "success");
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to send login code", "error");
    } finally {
      setProcessingAuth(false);
    }
  };

  // Step 2: Verify OTP
  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputOtp.trim()) {
      showToast("Please enter the verification code", "error");
      return;
    }

    setProcessingAuth(true);
    try {
      const res = await postApi<any>("/telegram/verify-otp", {
        phone_number: inputPhone.trim(),
        otp_code: inputOtp.trim(),
      });

      if (res.two_factor_required) {
        setLoginStep("2fa");
        showToast("2FA Password is required on this account", "info");
      } else {
        showToast("Telegram account authenticated successfully!", "success");
        closeLoginModal();
        await refreshAccount();
        await loadAccounts();
        await refreshChannels();
      }
    } catch (err: any) {
      showToast(err?.response?.data?.message || "OTP verification failed", "error");
    } finally {
      setProcessingAuth(false);
    }
  };

  // Step 3: Verify 2FA Password
  const handleVerify2fa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputPassword.trim()) {
      showToast("Please enter your 2FA password", "error");
      return;
    }

    setProcessingAuth(true);
    try {
      await postApi("/telegram/verify-2fa", {
        phone_number: inputPhone.trim(),
        password: inputPassword.trim(),
      });
      showToast("2FA Password verified and account authenticated!", "success");
      closeLoginModal();
      await refreshAccount();
      await loadAccounts();
      await refreshChannels();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "2FA verification failed", "error");
    } finally {
      setProcessingAuth(false);
    }
  };

  const closeLoginModal = () => {
    setShowLoginModal(false);
    setLoginStep("phone");
    setInputPhone("");
    setInputOtp("");
    setInputPassword("");
  };

  const isAuth = account?.is_authenticated;

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">System & Account Settings</h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Manage connected Telegram accounts, change active phone number & configure sessions
          </p>
        </div>

        <button
          onClick={() => {
            setInputPhone("");
            setLoginStep("phone");
            setShowLoginModal(true);
          }}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Connect New Account</span>
        </button>
      </div>

      {/* Main Telegram Session Card */}
      {isAuth ? (
        <div className="bg-zinc-900/40 border border-zinc-800 rounded p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="w-5 h-5 text-zinc-300" />
              <div>
                <h3 className="text-sm font-semibold text-zinc-100">Primary Active Session</h3>
                <p className="text-[11px] font-mono text-zinc-400">
                  Current MTProto client session used for channel broadcasts and join requests
                </p>
              </div>
            </div>

            <span className="text-xs font-mono uppercase px-2.5 py-1 rounded border font-semibold bg-zinc-800 border-zinc-700 text-zinc-200">
              Authenticated
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs font-mono">
            <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
              <span className="text-zinc-500 text-[10px] uppercase">Active Phone Number</span>
              <div className="text-zinc-200 font-semibold">{account?.phone_number || "Not connected"}</div>
            </div>

            <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
              <span className="text-zinc-500 text-[10px] uppercase">Telegram User ID</span>
              <div className="text-zinc-200 font-semibold">
                {account?.telegram_user_id || "N/A"}
              </div>
            </div>

            <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
              <span className="text-zinc-500 text-[10px] uppercase">Telegram Account Name</span>
              <div className="text-zinc-200 font-semibold">
                {account?.first_name || "N/A"} {account?.username ? `(@${account.username})` : ""}
              </div>
            </div>

            <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
              <span className="text-zinc-500 text-[10px] uppercase">Session File</span>
              <div className="text-zinc-200 font-semibold truncate">
                {account?.session_available ? "sessions/session_*.session (Active)" : "None"}
              </div>
            </div>
          </div>

          <div className="pt-2 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <button
                onClick={() => handleDisconnect(false)}
                disabled={disconnecting}
                className="px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 border border-zinc-800 rounded transition-colors disabled:opacity-40 flex items-center gap-1.5"
                title="Temporarily disconnect client without deleting session"
              >
                <Power className="w-3.5 h-3.5" />
                <span>Disconnect</span>
              </button>

              <button
                onClick={() => handleDisconnect(true)}
                disabled={disconnecting}
                className="px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-400 hover:text-zinc-200 border border-zinc-800 rounded transition-colors disabled:opacity-40 flex items-center gap-1.5"
                title="Delete session file and log out"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>Log Out</span>
              </button>
            </div>

            <button
              onClick={handleReconnect}
              disabled={reconnecting}
              className="flex items-center gap-2 px-4 py-2 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${reconnecting ? "animate-spin" : ""}`} />
              <span>{reconnecting ? "Validating Session..." : "Verify & Reconnect MTProto"}</span>
            </button>
          </div>
        </div>
      ) : (
        /* Unauthenticated / Logged Out State with Inline Login Form */
        <div className="bg-zinc-900/60 border border-zinc-800 rounded p-6 space-y-5">
          <div className="flex items-start gap-4">
            <div className="w-10 h-10 rounded bg-zinc-800 border border-zinc-700 flex items-center justify-center shrink-0 mt-0.5">
              <LogIn className="w-5 h-5 text-zinc-200" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-zinc-100 font-sans">
                No Active Telegram Session Connected
              </h3>
              <p className="text-xs text-zinc-400 font-mono mt-1">
                Your session is currently disconnected or logged out. Log in below with your phone number to authorize MTProto client access.
              </p>
            </div>
          </div>

          <div className="border-t border-zinc-800/80 pt-4">
            {loginStep === "phone" && (
              <form onSubmit={handleSendCode} className="space-y-4 max-w-md">
                <div className="space-y-1.5 font-mono">
                  <label className="text-xs text-zinc-400">Phone Number (with Country Code)</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="text"
                      required
                      placeholder="+918770286252"
                      value={inputPhone}
                      onChange={(e) => setInputPhone(e.target.value)}
                      className="flex-1 bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs text-zinc-100 focus:outline-none focus:border-zinc-600"
                    />
                    <button
                      type="submit"
                      disabled={processingAuth}
                      className="px-4 py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50 shrink-0 flex items-center gap-1.5"
                    >
                      <span>{processingAuth ? "Sending..." : "Send Code"}</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <p className="text-[11px] text-zinc-500 font-mono">
                    Telegram will send a verification code to your Telegram mobile/desktop app.
                  </p>
                </div>
              </form>
            )}

            {loginStep === "otp" && (
              <form onSubmit={handleVerifyOtp} className="space-y-4 max-w-md font-mono">
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-1.5 text-xs">
                  <div className="flex items-center gap-2 text-zinc-200 font-semibold">
                    <ShieldCheck className="w-4 h-4 text-zinc-400" />
                    <span>Check your Telegram App (Not SMS)</span>
                  </div>
                  <p className="text-zinc-400 leading-relaxed text-[11px]">
                    Telegram sent the code directly to your <strong className="text-zinc-200">Telegram app</strong> (chat named <span className="text-zinc-200 font-bold">"Telegram"</span>) on your phone or desktop, not via mobile SMS.
                  </p>
                  <p className="text-[10px] text-zinc-500">
                    Target: <span className="text-zinc-300 font-semibold">{inputPhone}</span> (Delivery: <span className="text-zinc-300 font-bold uppercase">{deliveryType}</span>)
                  </p>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs text-zinc-400">Verification Code</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="text"
                      required
                      placeholder="12345"
                      value={inputOtp}
                      onChange={(e) => setInputOtp(e.target.value)}
                      className="flex-1 bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-sm text-center tracking-widest text-zinc-100 focus:outline-none focus:border-zinc-600 font-bold"
                    />
                    <button
                      type="submit"
                      disabled={processingAuth}
                      className="px-4 py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50 shrink-0"
                    >
                      {processingAuth ? "Verifying..." : "Verify Code"}
                    </button>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setLoginStep("phone")}
                  className="text-xs text-zinc-500 hover:text-zinc-300 underline"
                >
                  Change phone number
                </button>
              </form>
            )}

            {loginStep === "2fa" && (
              <form onSubmit={handleVerify2fa} className="space-y-4 max-w-md font-mono">
                <div className="flex items-center gap-2 text-zinc-300 text-xs">
                  <KeyRound className="w-4 h-4 text-zinc-400" />
                  <span>Two-Factor Authentication is enabled on this Telegram account.</span>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs text-zinc-400">2FA Cloud Password</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="password"
                      required
                      placeholder="••••••••"
                      value={inputPassword}
                      onChange={(e) => setInputPassword(e.target.value)}
                      className="flex-1 bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs text-zinc-100 focus:outline-none focus:border-zinc-600"
                    />
                    <button
                      type="submit"
                      disabled={processingAuth}
                      className="px-4 py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50 shrink-0"
                    >
                      {processingAuth ? "Verifying..." : "Verify & Log In"}
                    </button>
                  </div>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Saved Accounts Switcher */}
      <div className="bg-zinc-900/40 border border-zinc-800 rounded p-5 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
          <div>
            <h3 className="text-sm font-semibold text-zinc-100">Saved Telegram Accounts</h3>
            <p className="text-[11px] font-mono text-zinc-400">
              Switch between multiple numbers or add secondary admin accounts
            </p>
          </div>
          <button
            onClick={loadAccounts}
            className="p-1 rounded text-zinc-400 hover:text-zinc-200 bg-zinc-950 border border-zinc-800"
            title="Refresh accounts"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingAccounts ? "animate-spin" : ""}`} />
          </button>
        </div>

        <div className="divide-y divide-zinc-800/60 font-mono text-xs">
          {accounts.length === 0 ? (
            <div className="py-6 text-center text-zinc-500">No registered accounts found.</div>
          ) : (
            accounts.map((acc) => (
              <div
                key={acc.id}
                className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-zinc-100 font-sans">
                      {acc.first_name || "Telegram User"} {acc.last_name || ""}{" "}
                      {acc.username ? `(@${acc.username})` : ""}
                    </span>
                    {acc.is_active && isAuth && (
                      <span className="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded bg-zinc-800 border border-zinc-700 text-zinc-200">
                        Primary Active
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] text-zinc-400 flex items-center gap-3">
                    <span>Phone: {acc.phone_number}</span>
                    <span>Status: {acc.auth_status}</span>
                    {acc.last_connected_at && (
                      <span className="text-zinc-500">
                        {acc.auth_status === "authenticated" ? "Connected: " : "Last seen: "}
                        {formatISTDate(acc.last_connected_at)}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {acc.auth_status === "authenticated" ? (
                    !acc.is_active || !isAuth ? (
                      <button
                        onClick={() => handleSwitchAccount(acc)}
                        disabled={switchingAccountId === acc.id}
                        className="px-2.5 py-1 text-[11px] bg-zinc-800 hover:bg-zinc-700 text-zinc-200 rounded border border-zinc-700 transition-colors disabled:opacity-50"
                      >
                        {switchingAccountId === acc.id ? "Switching..." : "Switch to this Account"}
                      </button>
                    ) : (
                      <span className="text-[11px] text-zinc-500">In Use</span>
                    )
                  ) : (
                    <button
                      onClick={() => handleSwitchAccount(acc)}
                      className="px-2.5 py-1 text-[11px] bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold rounded transition-colors"
                    >
                      Authenticate with this Phone
                    </button>
                  )}

                  <button
                    onClick={() => handleDeleteAccount(acc.id)}
                    className="p-1 text-zinc-500 hover:text-zinc-200 transition-colors"
                    title="Delete Account"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Backend Infrastructure Overview */}
      <div className="bg-zinc-900/40 border border-zinc-800 rounded p-5 space-y-4">
        <h3 className="text-sm font-semibold text-zinc-100 flex items-center gap-2">
          <Server className="w-4 h-4 text-zinc-400" />
          <span>Architecture & Database Pipeline</span>
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs font-mono">
          <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
            <span className="text-zinc-500 text-[10px] uppercase">FastAPI Backend</span>
            <div className="text-zinc-200">http://localhost:8000</div>
            <div className="text-zinc-500 text-[10px]">Swagger Docs at /docs</div>
          </div>

          <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
            <span className="text-zinc-500 text-[10px] uppercase">MySQL Schema</span>
            <div className="text-zinc-200">{dbName}</div>
            <div className="text-zinc-500 text-[10px]">Loaded dynamically from .env</div>
          </div>

          <div className="bg-zinc-950/60 p-3 rounded border border-zinc-800 space-y-1">
            <span className="text-zinc-500 text-[10px] uppercase">Design Standard</span>
            <div className="text-zinc-200">Monochrome / Zinc</div>
            <div className="text-zinc-500 text-[10px]">Zero neon/vibrant accents</div>
          </div>
        </div>
      </div>

      {/* Modal: Connect New Account / Change Number */}
      {showLoginModal && (
        <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-md w-full p-6 space-y-5 shadow-2xl font-mono">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <div className="flex items-center gap-2">
                <Phone className="w-4 h-4 text-zinc-300" />
                <h3 className="text-sm font-semibold text-zinc-100 font-sans">
                  {loginStep === "phone" && "Connect Telegram Account"}
                  {loginStep === "otp" && "Verify Telegram Code"}
                  {loginStep === "2fa" && "Enter 2FA Password"}
                </h3>
              </div>
              <button
                onClick={closeLoginModal}
                className="text-zinc-500 hover:text-zinc-300"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Step 1: Phone input */}
            {loginStep === "phone" && (
              <form onSubmit={handleSendCode} className="space-y-4">
                <p className="text-xs text-zinc-400 font-sans">
                  Enter the phone number with country code (e.g. <span className="text-zinc-200 font-mono">+918770286252</span>). Telegram will send a verification code to your Telegram app or SMS.
                </p>

                <div className="space-y-1.5">
                  <label className="text-xs text-zinc-400">Phone Number</label>
                  <input
                    type="text"
                    required
                    placeholder="+918770286252"
                    value={inputPhone}
                    onChange={(e) => setInputPhone(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs text-zinc-100 focus:outline-none focus:border-zinc-600"
                  />
                </div>

                <div className="flex items-center justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={closeLoginModal}
                    className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={processingAuth}
                    className="flex items-center gap-1.5 px-4 py-1.5 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50"
                  >
                    <span>{processingAuth ? "Sending Code..." : "Send Verification Code"}</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </form>
            )}

            {/* Step 2: OTP input */}
            {loginStep === "otp" && (
              <form onSubmit={handleVerifyOtp} className="space-y-4">
                <div className="p-3 bg-zinc-950 border border-zinc-800 rounded space-y-1.5 text-xs">
                  <div className="flex items-center gap-2 text-zinc-200 font-semibold">
                    <ShieldCheck className="w-4 h-4 text-zinc-400" />
                    <span>Check your Telegram App (Not SMS)</span>
                  </div>
                  <p className="text-zinc-400 leading-relaxed text-[11px]">
                    Telegram sent the code directly to your <strong className="text-zinc-200">Telegram app</strong> (in the chat named <span className="text-zinc-200 font-bold">"Telegram"</span>) on your phone or desktop, not via mobile SMS.
                  </p>
                  <p className="text-[10px] text-zinc-500">
                    Target: <span className="text-zinc-300 font-semibold">{inputPhone}</span> (Delivery: <span className="text-zinc-300 font-bold uppercase">{deliveryType}</span>)
                  </p>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs text-zinc-400">Enter Code</label>
                  <input
                    type="text"
                    required
                    placeholder="12345"
                    value={inputOtp}
                    onChange={(e) => setInputOtp(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-sm text-center tracking-widest text-zinc-100 focus:outline-none focus:border-zinc-600 font-bold"
                  />
                </div>

                <div className="flex items-center justify-between pt-2">
                  <button
                    type="button"
                    onClick={() => setLoginStep("phone")}
                    className="text-xs text-zinc-500 hover:text-zinc-300 underline"
                  >
                    Change Number
                  </button>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={closeLoginModal}
                      className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition-colors"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={processingAuth}
                      className="px-4 py-1.5 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50"
                    >
                      {processingAuth ? "Verifying..." : "Verify Code"}
                    </button>
                  </div>
                </div>
              </form>
            )}

            {/* Step 3: 2FA Password input */}
            {loginStep === "2fa" && (
              <form onSubmit={handleVerify2fa} className="space-y-4">
                <div className="flex items-center gap-2 text-zinc-300 text-xs">
                  <KeyRound className="w-4 h-4 text-zinc-400" />
                  <span>Two-Factor Authentication is enabled for this Telegram account.</span>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs text-zinc-400">2FA Cloud Password</label>
                  <input
                    type="password"
                    required
                    placeholder="••••••••"
                    value={inputPassword}
                    onChange={(e) => setInputPassword(e.target.value)}
                    className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-xs text-zinc-100 focus:outline-none focus:border-zinc-600"
                  />
                </div>

                <div className="flex items-center justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={closeLoginModal}
                    className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={processingAuth}
                    className="px-4 py-1.5 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50"
                  >
                    {processingAuth ? "Verifying..." : "Verify & Log In"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
