import React from "react";
import { AppProvider, useApp } from "./context/AppContext";
import { Sidebar } from "./components/layout/Sidebar";
import { Header } from "./components/layout/Header";
import { ToastContainer } from "./components/layout/ToastContainer";

import { DashboardView } from "./views/DashboardView";
import { DashboardV2View } from "./views/DashboardV2View";
import { RequestsView } from "./views/RequestsView";
import { ChannelsView } from "./views/ChannelsView";
import { PostsView } from "./views/PostsView";
import { MetaAdsView } from "./views/MetaAdsView";
import { PlaygroundView } from "./views/PlaygroundView";
import { CrmView } from "./views/CrmView";
import { AutomationView } from "./views/AutomationView";
import { SettingsView } from "./views/SettingsView";

const AppContent: React.FC = () => {
  const { activeView } = useApp();

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-zinc-950 text-zinc-100 font-sans selection:bg-zinc-800 selection:text-zinc-100">
      {/* Permanent Left Sidebar */}
      <Sidebar />

      {/* Main Content Pane */}
      <div className="flex-1 flex flex-col h-full overflow-hidden">
        <Header />

        <main
          className={`flex-1 min-h-0 ${
            activeView === "meta_ads" ? "flex flex-col overflow-hidden" : "overflow-y-auto p-6"
          }`}
        >
          {activeView === "dashboard" && <DashboardView />}
          {activeView === "dashboard_v2" && <DashboardV2View />}
          {activeView === "requests" && <RequestsView />}
          {activeView === "channels" && <ChannelsView />}
          {activeView === "posts" && <PostsView />}
          {activeView === "meta_ads" && <MetaAdsView />}
          {activeView === "playground" && <PlaygroundView />}
          {activeView === "crm" && <CrmView />}
          {activeView === "automation" && <AutomationView />}
          {activeView === "settings" && <SettingsView />}
        </main>
      </div>

      {/* Floating System Toasts */}
      <ToastContainer />
    </div>
  );
};

class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error?.message || "Unexpected rendering error" };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-zinc-950 text-zinc-100 flex items-center justify-center p-6 font-mono">
          <div className="max-w-md w-full bg-zinc-900 border border-zinc-800 rounded p-5 space-y-3">
            <div className="text-sm font-semibold text-zinc-100">UI Render Error</div>
            <div className="text-xs text-zinc-400 break-words">{this.state.message}</div>
            <button
              onClick={() => window.location.reload()}
              className="px-3 py-1.5 text-xs bg-zinc-100 text-zinc-950 font-semibold rounded hover:bg-zinc-200"
            >
              Reload Page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <AppProvider>
        <AppContent />
      </AppProvider>
    </ErrorBoundary>
  );
};

export default App;

