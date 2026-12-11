import React from "react";
import { X, CheckCircle, AlertCircle, Info } from "lucide-react";
import { useApp } from "../../context/AppContext";

export const ToastContainer: React.FC = () => {
  const { toasts, dismissToast } = useApp();

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      {toasts.map((toast) => {
        let Icon = Info;
        if (toast.type === "success") Icon = CheckCircle;
        if (toast.type === "error") Icon = AlertCircle;

        return (
          <div
            key={toast.id}
            className="pointer-events-auto flex items-start gap-3 bg-zinc-900 border border-zinc-700/80 p-3 rounded shadow-lg text-xs font-mono text-zinc-200 animate-in fade-in slide-in-from-bottom-2 duration-150"
          >
            <Icon className="w-4 h-4 text-zinc-400 flex-shrink-0 mt-0.5" />
            <div className="flex-1 leading-relaxed text-zinc-300">{toast.message}</div>
            <button
              onClick={() => dismissToast(toast.id)}
              className="text-zinc-400 hover:text-zinc-200 transition-colors p-0.5"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};

