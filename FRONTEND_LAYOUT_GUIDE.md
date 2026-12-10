# Minimalist Monochrome Dashboard Layout Guide

A modular, reusable frontend layout template built with **React**, **TypeScript**, **Tailwind CSS**, and **Lucide React**. Designed with a high-density, dark monochrome (`zinc`) palette, crisp borders, and monospace accents suitable for CRM, SaaS, DevOps, and analytical dashboards.

---

## 1. Visual Layout Architecture

```text
+-----------------------------------------------------------------------------------+
|  SIDEBAR (w-64)      |  HEADER (h-14, sticky top-0, backdrop-blur)                |
|  - Brand / Logo      |  - Global Entity Selector (Dropdown)                       |
|  - Navigation Items  |  - Filter Pills (7D / 30D / 90D / ALL)                     |
|    * Overview        |  - Manual Sync / Action Button                             |
|    * Entity Hub      +------------------------------------------------------------+
|    * Analytics       |  MAIN CONTENT VIEW (flex-1 overflow-y-auto p-6)            |
|    * CRM Contacts    |                                                            |
|    * Automation      |  [ KPI Metric Cards Grid: 1 col sm / 2 md / 4 lg ]         |
|    * Settings        |                                                            |
|                      |  [ Filter / Search Bar ]                                   |
|                      |                                                            |
|  - Bottom Status     |  [ Responsive Data Table / Content Cards ]                 |
|    Connection Widget |                                                            |
+----------------------+------------------------------------------------------------+
|  FLOATING TOAST CONTAINER (fixed bottom-4 right-4 z-50)                           |
+-----------------------------------------------------------------------------------+
```

---

## 2. Design System & Theme Rules

| Element | Tailwind Classes | Purpose |
| :--- | :--- | :--- |
| **Page Background** | `bg-zinc-950 text-zinc-100 font-sans` | Deep true dark background |
| **Card / Container** | `bg-zinc-900/60 border border-zinc-800 rounded` | Semi-translucent panels with subtle border |
| **Header / Sticky Bar** | `bg-zinc-950/80 backdrop-blur border-b border-zinc-800` | Frosted sticky header |
| **Active Nav Link** | `bg-zinc-800 text-zinc-50 font-semibold border border-zinc-700/60` | High-contrast selected state |
| **Inactive Nav Link** | `text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900` | Subdued interactive links |
| **Primary Action Button** | `bg-zinc-100 text-zinc-950 hover:bg-zinc-200 font-medium text-xs rounded px-3 py-1.5` | Crisp white-on-dark focal button |
| **Secondary Button** | `bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-700/60` | Subtle utility button |
| **Monospace Accents** | `font-mono text-xs tracking-tight` | Used for numbers, IDs, dates, badges, and statuses |

---

## 3. Quick Start Setup for a New Project

### Step 1: Install Dependencies
```bash
npm create vite@latest my-dashboard -- --template react-ts
cd my-dashboard
npm install lucide-react clsx tailwind-merge
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
```

### Step 2: Configure `tailwind.config.js`
```javascript
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
```

### Step 3: Base CSS (`src/index.css`)
```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  body {
    @apply bg-zinc-950 text-zinc-100 antialiased overflow-hidden select-none;
  }

  /* Thin Minimalist Scrollbar */
  ::-webkit-scrollbar {
    width: 6px;
    height: 6px;
  }
  ::-webkit-scrollbar-track {
    background: transparent;
  }
  ::-webkit-scrollbar-thumb {
    background: #27272a; /* zinc-800 */
    border-radius: 3px;
  }
  ::-webkit-scrollbar-thumb:hover {
    background: #3f3f46; /* zinc-700 */
  }
}
```

---

## 4. Reusable Core Components

### A. Root App Shell (`src/App.tsx`)
```tsx
import React from "react";
import { AppProvider, useApp } from "./context/AppContext";
import { Sidebar } from "./components/layout/Sidebar";
import { Header } from "./components/layout/Header";
import { ToastContainer } from "./components/layout/ToastContainer";

// Import your views here
import { OverviewView } from "./views/OverviewView";

const AppContent: React.FC = () => {
  const { activeView } = useApp();

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-zinc-950 text-zinc-100 font-sans">
      {/* 1. Left Fixed Sidebar */}
      <Sidebar />

      {/* 2. Main Content Column */}
      <div className="flex-1 flex flex-col h-full overflow-hidden">
        <Header />
        <main className="flex-1 overflow-y-auto p-6">
          {activeView === "overview" && <OverviewView />}
          {/* Add more views here */}
        </main>
      </div>

      {/* 3. Global Toasts */}
      <ToastContainer />
    </div>
  );
};

export const App: React.FC = () => (
  <AppProvider>
    <AppContent />
  </AppProvider>
);

export default App;
```

---

### B. Global Context (`src/context/AppContext.tsx`)
```tsx
import React, { createContext, useContext, useState, ReactNode } from "react";

export type NavView = "overview" | "items" | "analytics" | "settings";
export type DateRange = "7d" | "30d" | "90d" | "all";

interface Toast {
  id: string;
  type: "success" | "error" | "info";
  message: string;
}

interface AppContextType {
  activeView: NavView;
  setActiveView: (view: NavView) => void;
  selectedFilter: string | null;
  setSelectedFilter: (id: string | null) => void;
  dateRange: DateRange;
  setDateRange: (range: DateRange) => void;
  toasts: Toast[];
  showToast: (message: string, type?: "success" | "error" | "info") => void;
  removeToast: (id: string) => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [activeView, setActiveView] = useState<NavView>("overview");
  const [selectedFilter, setSelectedFilter] = useState<string | null>(null);
  const [dateRange, setDateRange] = useState<DateRange>("30d");
  const [toasts, setToasts] = useState<Toast[]>([]);

  const showToast = (message: string, type: "success" | "error" | "info" = "info") => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => removeToast(id), 4000);
  };

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  return (
    <AppContext.Provider
      value={{
        activeView,
        setActiveView,
        selectedFilter,
        setSelectedFilter,
        dateRange,
        setDateRange,
        toasts,
        showToast,
        removeToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used within AppProvider");
  return context;
};
```

---

### C. Sidebar Component (`src/components/layout/Sidebar.tsx`)
```tsx
import React from "react";
import { LayoutDashboard, Layers, BarChart3, Settings, Circle } from "lucide-react";
import { useApp, NavView } from "../../context/AppContext";

interface NavItem {
  id: NavView;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "items", label: "Items Hub", icon: Layers },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
];

export const Sidebar: React.FC = () => {
  const { activeView, setActiveView } = useApp();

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
              Project Name
            </span>
            <span className="text-[10px] font-mono text-zinc-500">v1.0 • Minimalist</span>
          </div>
        </div>

        {/* Navigation Links */}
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
                <Icon className={`w-4 h-4 ${isActive ? "text-zinc-100" : "text-zinc-400"}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer Connection Status Widget */}
      <div className="p-3 border-t border-zinc-800 bg-zinc-900/40">
        <div className="flex items-center justify-between text-[11px] mb-1">
          <span className="text-zinc-500 font-mono">Service Status</span>
          <span className="flex items-center gap-1.5 font-mono text-[10px] text-zinc-400">
            <Circle className="w-2 h-2 fill-emerald-500 text-emerald-500" />
            Online
          </span>
        </div>
        <div className="text-xs font-mono text-zinc-300 truncate">System Active</div>
      </div>
    </aside>
  );
};
```

---

### D. Header Component (`src/components/layout/Header.tsx`)
```tsx
import React, { useState } from "react";
import { RefreshCw, Filter } from "lucide-react";
import { useApp, DateRange } from "../../context/AppContext";

export const Header: React.FC = () => {
  const { selectedFilter, setSelectedFilter, dateRange, setDateRange } = useApp();
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = async () => {
    setRefreshing(true);
    setTimeout(() => setRefreshing(false), 600);
  };

  return (
    <header className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-30">
      <div className="h-14 px-6 flex items-center justify-between gap-4">
        {/* Left: Global Dropdown Selector */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-zinc-400 text-xs">
            <Filter className="w-4 h-4 text-zinc-400" />
            <span className="hidden sm:inline font-medium">Scope:</span>
          </div>
          <select
            value={selectedFilter ?? ""}
            onChange={(e) => setSelectedFilter(e.target.value || null)}
            className="bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs font-medium rounded px-3 py-1.5 focus:outline-none focus:border-zinc-600 cursor-pointer min-w-[200px]"
          >
            <option value="">— Global (All Entities) —</option>
            <option value="1">Primary Project</option>
            <option value="2">Secondary Workspace</option>
          </select>
        </div>

        {/* Right: Date Range Pills & Refresh Button */}
        <div className="flex items-center gap-3">
          <div className="flex items-center bg-zinc-900 border border-zinc-800 rounded p-0.5 text-xs font-mono">
            {(["7d", "30d", "90d", "all"] as DateRange[]).map((range) => (
              <button
                key={range}
                onClick={() => setDateRange(range)}
                className={`px-2 py-1 rounded transition-colors uppercase ${
                  dateRange === range
                    ? "bg-zinc-800 text-zinc-100 font-semibold"
                    : "text-zinc-500 hover:text-zinc-300"
                }`}
              >
                {range}
              </button>
            ))}
          </div>

          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-zinc-900 hover:bg-zinc-800 border border-zinc-800 text-zinc-300 text-xs font-medium rounded transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-zinc-400 ${refreshing ? "animate-spin" : ""}`} />
            <span>Sync</span>
          </button>
        </div>
      </div>
    </header>
  );
};
```

---

### E. Indian Standard Time (IST) Utilities (`src/lib/dateUtils.ts`)
```typescript
export const IST_TIMEZONE = "Asia/Kolkata";

export function formatIST(dateInput: string | number | Date | null | undefined, includeSeconds = true): string {
  if (!dateInput) return "—";
  const date = typeof dateInput === "number" ? new Date(dateInput < 1e11 ? dateInput * 1000 : dateInput) : new Date(dateInput);
  if (isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST_TIMEZONE,
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: includeSeconds ? "2-digit" : undefined,
    hour12: true,
  }).format(date) + " IST";
}

export function getCurrentISTTime(): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST_TIMEZONE,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
  }).format(new Date());
}
```

---

### F. Converter & Timezone Studio Modal (`src/components/common/ConverterModal.tsx`)
A complete two-way converter for:
- Live Indian Standard Time (IST, Asia/Kolkata) clock
- Unix Epoch Timestamp (seconds / ms) to IST and UTC
- UTC DateTime picker to IST (+05:30)
- USD to INR & Marketing Cost Per Lead (CPL) calculator

---

### G. KPI Metric Card (`src/components/common/MetricCard.tsx`)
```tsx
import React from "react";
import { LucideIcon } from "lucide-react";

interface MetricCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: LucideIcon;
  trend?: string;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  subtitle,
  icon: Icon,
  trend,
}) => (
  <div className="p-4 bg-zinc-900/60 border border-zinc-800 rounded flex flex-col justify-between">
    <div className="flex items-center justify-between text-zinc-400 mb-2">
      <span className="text-xs font-mono uppercase tracking-wider text-zinc-500">{title}</span>
      {Icon && <Icon className="w-4 h-4 text-zinc-500" />}
    </div>
    <div className="flex items-baseline gap-2">
      <span className="text-2xl font-mono font-bold text-zinc-100">{value}</span>
      {trend && <span className="text-xs font-mono text-zinc-400">{trend}</span>}
    </div>
    {subtitle && <p className="text-[11px] text-zinc-500 font-mono mt-1">{subtitle}</p>}
  </div>
);
```

---

### F. Minimalist Monochrome Data Table Pattern
```tsx
export const DataTableExample: React.FC = () => {
  return (
    <div className="border border-zinc-800 rounded overflow-hidden bg-zinc-900/40 font-mono">
      <table className="w-full text-left text-xs">
        <thead className="bg-zinc-900/90 border-b border-zinc-800 text-zinc-400 uppercase tracking-wider text-[10px]">
          <tr>
            <th className="px-4 py-3">ID</th>
            <th className="px-4 py-3">Name / Entity</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Date</th>
            <th className="px-4 py-3 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-800/60 text-zinc-300">
          <tr className="hover:bg-zinc-900/60 transition-colors">
            <td className="px-4 py-3 text-zinc-500">#001</td>
            <td className="px-4 py-3 font-semibold text-zinc-100">Production API Service</td>
            <td className="px-4 py-3">
              <span className="px-2 py-0.5 rounded text-[10px] bg-zinc-800 text-zinc-300 border border-zinc-700/60 uppercase">
                Active
              </span>
            </td>
            <td className="px-4 py-3 text-zinc-400">2026-11-25</td>
            <td className="px-4 py-3 text-right">
              <button className="px-2 py-1 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 rounded text-[11px] transition-colors">
                Inspect
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
};
```

---

### G. Minimal Action Modal
```tsx
import React from "react";
import { X } from "lucide-react";

interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}

export const Modal: React.FC<ModalProps> = ({ isOpen, onClose, title, children }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-zinc-900 border border-zinc-800 rounded max-w-md w-full p-6 space-y-4 shadow-2xl font-mono">
        <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
          <h3 className="text-sm font-semibold text-zinc-100">{title}</h3>
          <button onClick={onClose} className="text-zinc-500 hover:text-zinc-300">
            <X className="w-4 h-4" />
          </button>
        </div>
        <div>{children}</div>
      </div>
    </div>
  );
};
```

---

## 5. Summary of Key Files

```text
frontend/
├── src/
│   ├── components/
│   │   ├── common/
│   │   │   ├── MetricCard.tsx
│   │   │   └── Modal.tsx
│   │   └── layout/
│   │       ├── Header.tsx
│   │       ├── Sidebar.tsx
│   │       └── ToastContainer.tsx
│   ├── context/
│   │   └── AppContext.tsx
│   ├── views/
│   │   ├── OverviewView.tsx
│   │   └── SettingsView.tsx
│   ├── App.tsx
│   ├── index.css
│   └── main.tsx
├── tailwind.config.js
└── vite.config.ts
```

