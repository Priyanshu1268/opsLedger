import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchApprovals, fetchSettings, updateSettings } from "../services/api";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem("opsledger-theme") || "light");
  const [chaosMode, setChaosMode] = useState(false);
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState(0);
  const [pendingApprovalsList, setPendingApprovalsList] = useState([]);
  const [toasts, setToasts] = useState([]);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") root.classList.add("dark");
    else root.classList.remove("dark");
    localStorage.setItem("opsledger-theme", theme);
  }, [theme]);

  const addToast = useCallback((message, type = "info") => {
    const id = Math.random().toString(36).slice(2, 10);
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshGlobalState = useCallback(async () => {
    try {
      const [settingsData, aprData] = await Promise.all([
        fetchSettings(),
        fetchApprovals("PENDING"),
      ]);
      setChaosMode(Boolean(settingsData?.settings?.chaos_mode_enabled));
      const items = aprData?.items || [];
      setPendingApprovalsList(items);
      setPendingApprovalsCount(items.length);
    } catch {
      // Backend may be starting up
    }
  }, []);

  useEffect(() => {
    refreshGlobalState();
  }, [refreshGlobalState]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  const toggleChaosMode = useCallback(
    async (nextValue) => {
      const target = typeof nextValue === "boolean" ? nextValue : !chaosMode;
      setChaosMode(target);
      try {
        await updateSettings({ chaos_mode_enabled: target });
        addToast(
          target
            ? "Chaos Mode ENABLED — ORD-CHAOS-503 & ORD-CHAOS-PARTIAL will trigger real fault recovery."
            : "Chaos Mode disabled.",
          target ? "warning" : "success"
        );
      } catch (err) {
        setChaosMode(!target);
        addToast(`Failed to toggle Chaos Mode: ${err.message}`, "error");
      }
    },
    [chaosMode, addToast]
  );

  return (
    <AppContext.Provider
      value={{
        theme,
        setTheme,
        toggleTheme,
        chaosMode,
        toggleChaosMode,
        pendingApprovalsCount,
        pendingApprovalsList,
        refreshGlobalState,
        toasts,
        addToast,
        dismissToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
