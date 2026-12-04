import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  ShieldAlert,
  Users,
} from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import type { DashboardSummary, DutyRoster, TrainingComplianceRow } from "../types";
import type { NavTab } from "../components/Layout";
import { Badge, statusVariant } from "../components/Badge";
import { useAuth } from "../context/AuthContext";

interface DashboardPageProps {
  onNavigate: (tab: NavTab) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ onNavigate }) => {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [activeRosters, setActiveRosters] = useState<DutyRoster[]>([]);
  const [complianceAlerts, setComplianceAlerts] = useState<TrainingComplianceRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [dash, rosters] = await Promise.all([
          apiRequest<DashboardSummary>("/api/reports/dashboard"),
          apiRequest<DutyRoster[]>("/api/rosters"),
        ]);
        if (cancelled) return;
        setSummary(dash);
        setActiveRosters(rosters.filter((r) => r.status !== "CANCELLED").slice(0, 6));

        if (user && user.role !== "CREW") {
          const comp = await apiRequest<TrainingComplianceRow[]>("/api/reports/training-compliance");
          if (!cancelled) {
            setComplianceAlerts(comp.filter((c) => c.status !== "VALID").slice(0, 6));
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Failed to load dashboard metrics.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (loading) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading supervisor dashboard...</div>;
  }

  if (error) {
    return (
      <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-sm text-rose-700">
        {error}
      </div>
    );
  }

  if (!summary) return null;

  const kpis = [
    {
      label: "Total Demo Crew",
      value: summary.total_employees,
      sub: `${summary.active_employees} Active`,
      icon: <Users className="h-5 w-5 text-rail-blue" />,
      onClick: () => onNavigate("crew"),
    },
    {
      label: "Signed-On Duties",
      value: summary.signed_on_duties,
      sub: `${summary.scheduled_duties_next_48h} scheduled next 48h`,
      icon: <CalendarClock className="h-5 w-5 text-emerald-600" />,
      onClick: () => onNavigate("roster"),
    },
    {
      label: "Training / Medical Alerts",
      value: summary.expired_qualifications + summary.expiring_qualifications,
      sub: `${summary.expired_qualifications} expired, ${summary.expiring_qualifications} expiring <=30d`,
      icon: <ShieldAlert className="h-5 w-5 text-amber-600" />,
      onClick: () => onNavigate(user?.role === "CREW" ? "self-service" : "reports"),
    },
    {
      label: "Pending Leave Requests",
      value: summary.pending_leave_requests,
      sub: `${summary.duties_with_rule_warnings} roster(s) w/ rule warnings`,
      icon: <ClipboardList className="h-5 w-5 text-rose-600" />,
      onClick: () => onNavigate("leaves"),
    },
  ];

  return (
    <div className="space-y-6">
      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpis.map((card) => (
          <button
            key={card.label}
            onClick={card.onClick}
            className="text-left bg-white rounded-xl border border-slate-200 p-5 shadow-sm hover:border-slate-300 hover:shadow transition"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                {card.label}
              </span>
              <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">{card.icon}</div>
            </div>
            <div className="mt-3 text-3xl font-bold text-slate-900">{card.value}</div>
            <div className="mt-1 text-xs text-slate-500">{card.sub}</div>
          </button>
        ))}
      </div>

      {/* Lobby Availability Breakdown */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Base Lobby Availability (Synthetic)</h2>
            <p className="text-xs text-slate-500">
              Real-time readiness snapshot across demonstration crew lobbies
            </p>
          </div>
          <button
            onClick={() => onNavigate("roster")}
            className="text-xs font-semibold text-rail-blue hover:underline"
          >
            Open Roster Calendar →
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {summary.lobby_breakdown.map((lobby) => {
            const availPct = lobby.total_crew ? Math.round((lobby.available_crew / lobby.total_crew) * 100) : 0;
            const onDutyPct = lobby.total_crew ? Math.round((lobby.signed_on_crew / lobby.total_crew) * 100) : 0;
            const leavePct = lobby.total_crew ? Math.round((lobby.on_leave_crew / lobby.total_crew) * 100) : 0;
            return (
              <div key={lobby.base_lobby} className="rounded-lg border border-slate-200 p-4 bg-slate-50/50">
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold text-sm text-slate-900">{lobby.base_lobby}</span>
                  <span className="text-xs text-slate-500">{lobby.total_crew} total crew</span>
                </div>
                <div className="h-3 w-full rounded-full bg-slate-200 overflow-hidden flex">
                  <div className="bg-emerald-500 h-full" style={{ width: `${availPct}%` }} title="Available" />
                  <div className="bg-sky-500 h-full" style={{ width: `${onDutyPct}%` }} title="Signed On" />
                  <div className="bg-amber-500 h-full" style={{ width: `${leavePct}%` }} title="On Leave" />
                </div>
                <div className="mt-2.5 flex flex-wrap gap-3 text-xs text-slate-600">
                  <span className="flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-emerald-500" /> Available: {lobby.available_crew}
                  </span>
                  <span className="flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-sky-500" /> Signed On: {lobby.signed_on_crew}
                  </span>
                  <span className="flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-amber-500" /> Leave: {lobby.on_leave_crew}
                  </span>
                  {lobby.training_hold_crew > 0 && (
                    <span className="flex items-center gap-1 text-rose-600 font-medium">
                      <span className="h-2 w-2 rounded-full bg-rose-500" /> Hold: {lobby.training_hold_crew}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Two-Column Operational Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900">Active & Upcoming Duties</h2>
            <button
              onClick={() => onNavigate("roster")}
              className="text-xs font-medium text-rail-blue hover:underline"
            >
              View All
            </button>
          </div>
          {activeRosters.length === 0 ? (
            <p className="text-sm text-slate-500 py-4">No active duty rosters found.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {activeRosters.map((r) => (
                <div key={r.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-slate-900">{r.duty_code}</span>
                      <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
                      {r.rule_warnings.length > 0 && (
                        <Badge variant="amber">{r.rule_warnings.length} Warning</Badge>
                      )}
                    </div>
                    <div className="text-xs text-slate-600 mt-0.5 truncate">
                      {r.employee_name} ({r.employee_code}) · {r.sign_on_station} → {r.sign_off_station}
                    </div>
                  </div>
                  <div className="text-right text-xs text-slate-500 shrink-0">
                    <div>{new Date(r.scheduled_start).toLocaleDateString()}</div>
                    <div>{r.duration_hours}h</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-900">
              Qualification & Training Expiry Alerts
            </h2>
            {user?.role !== "CREW" && (
              <button
                onClick={() => onNavigate("reports")}
                className="text-xs font-medium text-rail-blue hover:underline"
              >
                Compliance Report
              </button>
            )}
          </div>
          {user?.role === "CREW" ? (
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-4 text-xs text-slate-600">
              Use <strong>My Duty & Rest Portal</strong> to check your personal Medical PME, Safety
              Refresher, and LRD expiry dates.
            </div>
          ) : complianceAlerts.length === 0 ? (
            <div className="flex items-center gap-2 text-sm text-emerald-700 py-4">
              <CheckCircle2 className="h-4 w-4" /> All qualifications are currently valid.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {complianceAlerts.map((item) => (
                <div key={`${item.employee_id}-${item.code}`} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      {item.status === "EXPIRED" ? (
                        <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
                      ) : (
                        <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                      )}
                      <span className="font-medium text-sm text-slate-900 truncate">{item.full_name}</span>
                      <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5 truncate">
                      {item.title} ({item.employee_code})
                    </div>
                  </div>
                  <div className="text-right text-xs font-medium text-slate-600 shrink-0">
                    {item.days_remaining < 0
                      ? `${Math.abs(item.days_remaining)}d overdue`
                      : `${item.days_remaining}d left`}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
