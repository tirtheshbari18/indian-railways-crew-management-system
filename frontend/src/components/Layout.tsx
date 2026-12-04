import React, { useState } from "react";
import {
  AlertTriangle,
  CalendarDays,
  ClipboardCheck,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldAlert,
  Sliders,
  TrainFront,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { Badge } from "./Badge";

export type NavTab =
  | "dashboard"
  | "self-service"
  | "roster"
  | "crew"
  | "leaves"
  | "rules"
  | "reports";

interface LayoutProps {
  activeTab: NavTab;
  onNavigate: (tab: NavTab) => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({ activeTab, onNavigate, children }) => {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems: { id: NavTab; label: string; icon: React.ReactNode; roles?: string[] }[] = [
    { id: "dashboard", label: "Supervisor Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "self-service", label: "My Duty & Rest Portal", icon: <UserCheck className="h-4 w-4" /> },
    { id: "roster", label: "Roster Calendar", icon: <CalendarDays className="h-4 w-4" /> },
    { id: "crew", label: "Crew Directory", icon: <Users className="h-4 w-4" /> },
    { id: "leaves", label: "Leave & Availability", icon: <ClipboardCheck className="h-4 w-4" /> },
    { id: "rules", label: "Configurable Rules", icon: <Sliders className="h-4 w-4" /> },
    {
      id: "reports",
      label: "Reports & Audit Trail",
      icon: <FileBarChart2 className="h-4 w-4" />,
      roles: ["ADMIN", "SUPERVISOR", "AUDITOR"],
    },
  ];

  const visibleNav = navItems.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role))
  );

  const handleSelect = (id: NavTab) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      {/* Persistent Regulatory & Prototype Disclaimer Banner */}
      <div className="bg-amber-950 text-amber-100 px-4 py-2 text-xs flex items-center justify-center gap-2 border-b border-amber-800">
        <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0" />
        <span>
          <strong>PROTOTYPE / DEMO SYSTEM:</strong> Uses synthetic demo data only. Configurable duty/rest
          rules must be reviewed against current official Indian Railways / HOER rules before any real use.
          Not connected to live control systems.
        </span>
      </div>

      <div className="flex flex-1 min-h-0">
        {/* Desktop Sidebar */}
        <aside className="hidden lg:flex lg:w-64 lg:flex-col bg-rail-navy text-slate-100 shrink-0">
          <div className="p-5 border-b border-slate-700/70 flex items-center gap-3">
            <div className="h-10 w-10 rounded-lg bg-amber-500/20 border border-amber-400/40 flex items-center justify-center text-amber-300">
              <TrainFront className="h-6 w-6" />
            </div>
            <div>
              <div className="font-bold text-sm tracking-wide">RCMS Prototype</div>
              <div className="text-[11px] text-slate-300">Crew Roster & Duty Records</div>
            </div>
          </div>

          <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
            {visibleNav.map((item) => {
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => handleSelect(item.id)}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                    active
                      ? "bg-white/15 text-white shadow-sm"
                      : "text-slate-300 hover:bg-white/10 hover:text-white"
                  }`}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {user && (
            <div className="p-4 border-t border-slate-700/70 bg-slate-900/40">
              <div className="text-xs font-semibold text-white truncate">{user.full_name}</div>
              <div className="flex items-center justify-between mt-1.5">
                <span className="text-[11px] text-slate-400">@{user.username}</span>
                <Badge variant="amber">{user.role}</Badge>
              </div>
              <button
                onClick={logout}
                className="mt-3 w-full flex items-center justify-center gap-2 rounded-lg border border-slate-600 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800 transition"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          )}
        </aside>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <div
              className="fixed inset-0 bg-slate-900/60"
              onClick={() => setMobileOpen(false)}
            />
            <div className="relative z-10 w-64 bg-rail-navy text-slate-100 flex flex-col h-full">
              <div className="p-4 flex items-center justify-between border-b border-slate-700">
                <div className="flex items-center gap-2 font-bold text-sm">
                  <TrainFront className="h-5 w-5 text-amber-400" />
                  <span>RCMS Prototype</span>
                </div>
                <button
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close navigation"
                  className="p-1 rounded hover:bg-white/10"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <nav className="flex-1 p-3 space-y-1">
                {visibleNav.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => handleSelect(item.id)}
                    className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium ${
                      activeTab === item.id
                        ? "bg-white/15 text-white"
                        : "text-slate-300 hover:bg-white/10"
                    }`}
                  >
                    {item.icon}
                    <span>{item.label}</span>
                  </button>
                ))}
              </nav>
              {user && (
                <div className="p-4 border-t border-slate-700">
                  <div className="text-xs font-semibold">{user.full_name}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{user.role}</div>
                  <button
                    onClick={logout}
                    className="mt-3 w-full flex items-center justify-center gap-2 rounded-lg border border-slate-600 px-3 py-1.5 text-xs"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Main Content */}
        <div className="flex-1 flex flex-col min-w-0">
          <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setMobileOpen(true)}
                aria-label="Open menu"
                className="lg:hidden p-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <h1 className="text-base sm:text-lg font-semibold text-slate-900">
                  {visibleNav.find((i) => i.id === activeTab)?.label || "RCMS"}
                </h1>
                <p className="text-xs text-slate-500 hidden sm:block">
                  Synthetic Demo Lobby Network (NDLS-DEMO / BCT-DEMO / HWH-DEMO / SBC-DEMO)
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="hidden md:inline-flex items-center gap-1.5 rounded-md bg-slate-100 px-2.5 py-1 text-xs text-slate-600">
                <ShieldAlert className="h-3.5 w-3.5 text-slate-500" />
                PII Protection Active
              </span>
              {user && (
                <span className="text-xs font-medium text-slate-700 lg:hidden">
                  {user.username} ({user.role})
                </span>
              )}
            </div>
          </header>

          <main className="flex-1 p-4 sm:p-6 overflow-y-auto max-w-7xl w-full mx-auto">
            {children}
          </main>
        </div>
      </div>
    </div>
  );
};
