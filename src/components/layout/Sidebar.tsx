import React from "react";
import {
  LayoutDashboard,
  BarChart3,
  UserCheck,
  Radio,
  FileText,
  Target,
  FlaskConical,
  Users,
  Cpu,
  Settings,
  Circle,
} from "lucide-react";
import { useApp, NavView } from "../../context/AppContext";

interface NavItem {
  id: NavView;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Overview", icon: LayoutDashboard },
  { id: "dashboard_v2", label: "Dashboard V2", icon: BarChart3 },
  { id: "requests", label: "Join Requests", icon: UserCheck },
  { id: "channels", label: "Channels Hub", icon: Radio },
  { id: "posts", label: "Posts & Analytics", icon: FileText },
  { id: "meta_ads", label: "Meta Attribution", icon: Target },
  { id: "playground", label: "Playground", icon: FlaskConical },
  { id: "crm", label: "CRM Contacts", icon: Users },
  { id: "automation", label: "Automation", icon: Cpu },
  { id: "settings", label: "Settings", icon: Settings },
];

export const Sidebar: React.FC = () => {
  const { activeView, setActiveView, account } = useApp();

  return (
    <aside className="w-64 border-r border-zinc-800 bg-zinc-950 flex flex-col justify-between select-none">
      <div>
        {/* Brand Header */}
        <div className="h-14 border-b border-zinc-800 flex items-center px-4 gap-2.5">
          <div className="w-6 h-6 rounded bg-zinc-100 flex items-center justify-center text-zinc-950 font-mono font-bold text-xs">
            TG
          </div>
          <div className="flex flex-col">
            <span className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
              Telegram CRM
            </span>
            <span className="text-[10px] font-mono text-zinc-400">v2.0 • Minimalist</span>
          </div>
        </div>

        {/* Navigation list */}
        <nav className="p-2 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveView(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2 text-xs font-medium rounded transition-colors text-left ${
                  isActive
                    ? "bg-zinc-800 text-zinc-50 font-semibold border border-zinc-700/60"
                    : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900"
                }`}
              >
                <Icon
                  className={`w-4 h-4 ${
                    isActive ? "text-zinc-100" : "text-zinc-400 group-hover:text-zinc-300"
                  }`}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Telegram Account Status Pill */}
      <div className="p-3 border-t border-zinc-800 bg-zinc-900/40">
        <div className="flex items-center justify-between text-[11px] mb-1">
          <span className="text-zinc-400 font-medium">Session Status</span>
          <span className="flex items-center gap-1 font-mono text-[10px] text-zinc-400">
            <Circle
              className={`w-2 h-2 fill-current ${
                account?.is_authenticated ? "text-zinc-300" : "text-zinc-600"
              }`}
            />
            {account?.is_authenticated ? "Active" : "Offline"}
          </span>
        </div>
        <div className="text-xs font-mono text-zinc-300 truncate">
          {account?.is_authenticated
            ? account?.first_name || account?.phone_number
            : "Not Connected"}
        </div>
        {account?.is_authenticated && account?.username ? (
          <div className="text-[10px] font-mono text-zinc-400">@{account.username}</div>
        ) : !account?.is_authenticated ? (
          <div className="text-[10px] font-mono text-zinc-500">Log in required</div>
        ) : null}
      </div>
    </aside>
  );
};

