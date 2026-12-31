import React, { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  BookOpen,
  Bot,
  ChevronLeft,
  ChevronRight,
  FileCheck2,
  FlaskConical,
  LayoutDashboard,
  Menu,
  Moon,
  Package,
  RotateCcw,
  ScrollText,
  Search,
  Settings,
  ShieldAlert,
  Sun,
  Truck,
  Users,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { globalSearch } from "../services/api";
import { cn, formatINR } from "../utils/format";
import { StatusBadge, ToastContainer } from "./ui";

const NAV_GROUPS = [
  {
    label: "Core",
    items: [
      { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
      { to: "/workspace", label: "AI Support Workspace", icon: Bot },
    ],
  },
  {
    label: "Operations",
    items: [
      { to: "/orders", label: "Orders", icon: Package },
      { to: "/customers", label: "Customers", icon: Users },
      { to: "/shipments", label: "Shipments", icon: Truck },
      { to: "/refunds", label: "Refunds", icon: RotateCcw },
    ],
  },
  {
    label: "Intelligence & Safety",
    items: [
      { to: "/policies", label: "Policy Knowledge Base", icon: BookOpen },
      { to: "/traces", label: "Execution Traces", icon: Activity },
      { to: "/evaluations", label: "Evaluations", icon: FlaskConical },
      { to: "/audit-logs", label: "Audit Logs", icon: ScrollText },
    ],
  },
  {
    label: "System",
    items: [{ to: "/settings", label: "Settings", icon: Settings }],
  },
];

const ROUTE_TITLES = {
  "/": "Overview",
  "/workspace": "AI Support Workspace",
  "/orders": "Orders",
  "/customers": "Customers",
  "/shipments": "Shipments",
  "/refunds": "Refunds",
  "/policies": "Policy Knowledge Base",
  "/traces": "Agent Execution Traces",
  "/evaluations": "Evaluations",
  "/audit-logs": "Audit Logs",
  "/settings": "Settings",
};

export function AppShell() {
  const {
    theme,
    toggleTheme,
    chaosMode,
    toggleChaosMode,
    pendingApprovalsCount,
    pendingApprovalsList,
    toasts,
    dismissToast,
  } = useApp();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const searchRef = useRef(null);
  const location = useLocation();
  const navigate = useNavigate();

  const pageTitle = ROUTE_TITLES[location.pathname] || "OpsLedger";

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!searchQ.trim()) {
      setSearchResults(null);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await globalSearch(searchQ.trim());
        setSearchResults(res);
        setSearchOpen(true);
      } catch {
        setSearchResults(null);
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [searchQ]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const hasResults =
    searchResults &&
    (searchResults.orders?.length ||
      searchResults.customers?.length ||
      searchResults.refunds?.length ||
      searchResults.policies?.length);

  const renderSidebarContent = (isMobile = false) => (
    <div className="flex h-full flex-col">
      {/* Brand */}
      <div className="flex h-14 items-center justify-between border-b border-slate-200/80 px-4 dark:border-zinc-800">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-xs">
            <FileCheck2 className="h-4 w-4" />
          </div>
          {(!collapsed || isMobile) && (
            <div className="truncate">
              <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-zinc-50">
                OpsLedger
              </div>
              <div className="text-[10px] font-medium text-slate-500 dark:text-zinc-400">
                AI Operations Platform
              </div>
            </div>
          )}
        </div>
        {isMobile ? (
          <button
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-zinc-800"
          >
            <X className="h-4 w-4" />
          </button>
        ) : (
          <button
            onClick={() => setCollapsed((c) => !c)}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 lg:inline-flex dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            {(!collapsed || isMobile) && (
              <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-zinc-500">
                {group.label}
              </div>
            )}
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    title={collapsed && !isMobile ? item.label : undefined}
                    className={({ isActive }) =>
                      cn(
                        "group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors",
                        isActive
                          ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300"
                          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-zinc-400 dark:hover:bg-zinc-800/70 dark:hover:text-zinc-100",
                        collapsed && !isMobile && "justify-center px-2"
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    {(!collapsed || isMobile) && (
                      <span className="truncate flex-1">{item.label}</span>
                    )}
                    {(!collapsed || isMobile) &&
                      item.to === "/refunds" &&
                      pendingApprovalsCount > 0 && (
                        <span className="rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800 dark:bg-amber-500/20 dark:text-amber-300">
                          {pendingApprovalsCount}
                        </span>
                      )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom status */}
      {(!collapsed || isMobile) && (
        <div className="border-t border-slate-200/80 p-3 dark:border-zinc-800">
          <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-[11px] dark:bg-zinc-800/50">
            <span className="text-slate-500 dark:text-zinc-400">Policy Engine</span>
            <span className="inline-flex items-center gap-1.5 font-medium text-emerald-600 dark:text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Active
            </span>
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 dark:bg-zinc-950">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-slate-200/80 bg-white transition-all duration-200 lg:block dark:border-zinc-800 dark:bg-zinc-900/95",
          collapsed ? "w-[68px]" : "w-[244px]"
        )}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            onClick={() => setMobileOpen(false)}
            className="absolute inset-0 bg-slate-950/50"
          />
          <aside className="relative z-10 h-full w-64 border-r border-slate-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Topbar */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-xs lg:px-6 dark:border-zinc-800 dark:bg-zinc-900/90">
          <div className="flex min-w-0 items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden dark:hover:bg-zinc-800"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex min-w-0 items-center gap-1.5 text-xs text-slate-500 dark:text-zinc-400">
              <span className="hidden sm:inline">OpsLedger</span>
              <span className="hidden sm:inline">/</span>
              <span className="truncate text-sm font-semibold text-slate-900 dark:text-zinc-50">
                {pageTitle}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Global Search */}
            <div ref={searchRef} className="relative hidden md:block">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                onFocus={() => searchResults && setSearchOpen(true)}
                placeholder="Search orders, customers, policies..."
                className="w-60 rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:w-72 focus:border-indigo-500 focus:bg-white focus:outline-none transition-all dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100 dark:focus:bg-zinc-900"
              />
              {searchOpen && searchQ.trim() && (
                <div className="absolute right-0 top-10 z-50 w-80 rounded-xl border border-slate-200 bg-white p-2 shadow-xl dark:border-zinc-700 dark:bg-zinc-900">
                  {!hasResults ? (
                    <p className="px-3 py-4 text-center text-xs text-slate-500 dark:text-zinc-400">
                      No matching records for "{searchQ}".
                    </p>
                  ) : (
                    <div className="max-h-80 space-y-2 overflow-y-auto text-xs">
                      {searchResults.orders?.length > 0 && (
                        <div>
                          <div className="px-2 py-1 text-[10px] font-semibold uppercase text-slate-400">Orders</div>
                          {searchResults.orders.map((o) => (
                            <button
                              key={o.order_id}
                              onClick={() => {
                                setSearchOpen(false);
                                setSearchQ("");
                                navigate(`/orders?focus=${encodeURIComponent(o.order_id)}`);
                              }}
                              className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left hover:bg-slate-100 dark:hover:bg-zinc-800"
                            >
                              <div>
                                <div className="font-mono font-medium text-slate-900 dark:text-zinc-100">{o.order_id}</div>
                                <div className="truncate text-[11px] text-slate-500">{o.item_name}</div>
                              </div>
                              <StatusBadge value={o.status} />
                            </button>
                          ))}
                        </div>
                      )}
                      {searchResults.customers?.length > 0 && (
                        <div>
                          <div className="px-2 py-1 text-[10px] font-semibold uppercase text-slate-400">Customers</div>
                          {searchResults.customers.map((c) => (
                            <button
                              key={c.customer_id}
                              onClick={() => {
                                setSearchOpen(false);
                                setSearchQ("");
                                navigate(`/customers?focus=${encodeURIComponent(c.customer_id)}`);
                              }}
                              className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left hover:bg-slate-100 dark:hover:bg-zinc-800"
                            >
                              <div>
                                <div className="font-medium text-slate-900 dark:text-zinc-100">{c.name}</div>
                                <div className="text-[11px] text-slate-500">{c.customer_id} · {c.region}</div>
                              </div>
                            </button>
                          ))}
                        </div>
                      )}
                      {searchResults.policies?.length > 0 && (
                        <div>
                          <div className="px-2 py-1 text-[10px] font-semibold uppercase text-slate-400">Policies</div>
                          {searchResults.policies.map((p) => (
                            <button
                              key={p.filename}
                              onClick={() => {
                                setSearchOpen(false);
                                setSearchQ("");
                                navigate(`/policies?doc=${encodeURIComponent(p.filename)}`);
                              }}
                              className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left hover:bg-slate-100 dark:hover:bg-zinc-800"
                            >
                              <div>
                                <div className="font-medium text-slate-900 dark:text-zinc-100">{p.title}</div>
                                <div className="font-mono text-[11px] text-slate-500">{p.filename}</div>
                              </div>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Chaos Mode Toggle */}
            <button
              onClick={() => toggleChaosMode()}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors",
                chaosMode
                  ? "border-rose-300 bg-rose-50 text-rose-700 hover:bg-rose-100 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-300"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
              )}
              title="Toggle backend Chaos Mode fault injection"
            >
              <ShieldAlert className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Chaos:</span>
              <span>{chaosMode ? "ON" : "OFF"}</span>
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen((o) => !o);
                  setProfileOpen(false);
                }}
                className="relative rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
                title="Pending approvals & alerts"
              >
                <Bell className="h-4 w-4" />
                {pendingApprovalsCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-500 text-[9px] font-bold text-white">
                    {pendingApprovalsCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 top-10 z-50 w-72 rounded-xl border border-slate-200 bg-white p-3 shadow-xl dark:border-zinc-700 dark:bg-zinc-900">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-900 dark:text-zinc-100">
                      Pending Approvals ({pendingApprovalsCount})
                    </span>
                    <button
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/refunds?tab=approvals");
                      }}
                      className="text-[11px] font-medium text-indigo-600 hover:underline dark:text-indigo-400"
                    >
                      View all
                    </button>
                  </div>
                  {pendingApprovalsList.length === 0 ? (
                    <p className="py-4 text-center text-xs text-slate-500">All approvals resolved.</p>
                  ) : (
                    <div className="space-y-2 max-h-60 overflow-y-auto">
                      {pendingApprovalsList.slice(0, 5).map((a) => (
                        <button
                          key={a.approval_id}
                          onClick={() => {
                            setNotifOpen(false);
                            navigate("/refunds?tab=approvals");
                          }}
                          className="w-full rounded-lg border border-slate-100 bg-slate-50 p-2 text-left text-xs hover:border-indigo-200 dark:border-zinc-800 dark:bg-zinc-950"
                        >
                          <div className="flex justify-between font-medium">
                            <span className="font-mono">{a.order_id}</span>
                            <span className="font-mono text-indigo-600 dark:text-indigo-400">
                              {formatINR(a.amount_rupees)}
                            </span>
                          </div>
                          <div className="mt-0.5 truncate text-[11px] text-slate-500">{a.reason}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Theme toggle */}
            <button
              onClick={toggleTheme}
              className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
              title="Toggle light/dark theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* Profile menu */}
            <div className="relative">
              <button
                onClick={() => {
                  setProfileOpen((o) => !o);
                  setNotifOpen(false);
                }}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-600 text-xs font-semibold text-white ring-2 ring-indigo-500/20"
                title="Operations Lead"
              >
                OL
              </button>
              {profileOpen && (
                <div className="absolute right-0 top-10 z-50 w-52 rounded-xl border border-slate-200 bg-white p-2 shadow-xl dark:border-zinc-700 dark:bg-zinc-900 text-xs">
                  <div className="border-b border-slate-100 px-2.5 py-2 dark:border-zinc-800">
                    <div className="font-semibold text-slate-900 dark:text-zinc-50">Ops Lead</div>
                    <div className="text-[11px] text-slate-500">ops-lead@opsledger.io</div>
                  </div>
                  <button
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/settings");
                    }}
                    className="mt-1 flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-slate-700 hover:bg-slate-100 dark:text-zinc-300 dark:hover:bg-zinc-800"
                  >
                    <Settings className="h-3.5 w-3.5" /> Settings & Health
                  </button>
                  <button
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/evaluations");
                    }}
                    className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-slate-700 hover:bg-slate-100 dark:text-zinc-300 dark:hover:bg-zinc-800"
                  >
                    <FlaskConical className="h-3.5 w-3.5" /> Run Evaluations
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Scrollable Content */}
        <main className="flex-1 overflow-y-auto px-4 py-5 lg:px-6">
          <div className="mx-auto max-w-[1440px]">
            <Outlet />
          </div>
        </main>
      </div>

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
