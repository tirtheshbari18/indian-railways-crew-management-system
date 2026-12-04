import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  List,
  Play,
  Plus,
  ShieldAlert,
  Square,
  XCircle,
} from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DutyRoster, Employee, RuleValidationResult } from "../types";
import { Badge, statusVariant } from "../components/Badge";

function toLocalInputValue(dt: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export const RosterCalendarPage: React.FC = () => {
  const { user } = useAuth();
  const [rosters, setRosters] = useState<DutyRoster[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [viewMode, setViewMode] = useState<"calendar" | "list">("calendar");
  const [lobbyFilter, setLobbyFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [dutyTypeFilter, setDutyTypeFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Assign Duty Modal State
  const [showAssign, setShowAssign] = useState(false);
  const [dutyCode, setDutyCode] = useState(`DEMO-${Math.floor(10000 + Math.random() * 89999)}`);
  const [empId, setEmpId] = useState<string>("");
  const [dutyType, setDutyType] = useState<string>("RUNNING");
  const [baseLobby, setBaseLobby] = useState<string>("NDLS-DEMO");
  const [signOnStn, setSignOnStn] = useState<string>("NDLS-DEMO");
  const [signOffStn, setSignOffStn] = useState<string>("CNB-OUT-DEMO");
  const [startStr, setStartStr] = useState<string>(() => {
    const d = new Date(Date.now() + 24 * 3600 * 1000);
    d.setMinutes(0, 0, 0);
    return toLocalInputValue(d);
  });
  const [endStr, setEndStr] = useState<string>(() => {
    const d = new Date(Date.now() + 32 * 3600 * 1000);
    d.setMinutes(0, 0, 0);
    return toLocalInputValue(d);
  });
  const [trainRef, setTrainRef] = useState<string>("DEMO-EXP-205 (Synthetic)");
  const [overrideReason, setOverrideReason] = useState<string>("");
  const [validation, setValidation] = useState<RuleValidationResult | null>(null);
  const [checkingRules, setCheckingRules] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const canManage = user?.role === "ADMIN" || user?.role === "SUPERVISOR";

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (lobbyFilter) params.set("base_lobby", lobbyFilter);
      if (statusFilter) params.set("status", statusFilter);
      if (dutyTypeFilter) params.set("duty_type", dutyTypeFilter);
      const qs = params.toString() ? `?${params.toString()}` : "";

      const [rList, eList] = await Promise.all([
        apiRequest<DutyRoster[]>(`/api/rosters${qs}`),
        apiRequest<Employee[]>("/api/employees"),
      ]);
      setRosters(rList);
      setEmployees(eList);
      if (eList.length > 0 && !empId) {
        setEmpId(String(eList[0].id));
        setBaseLobby(eList[0].base_lobby);
        setSignOnStn(eList[0].base_lobby);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load rosters.");
    } finally {
      setLoading(false);
    }
  }, [lobbyFilter, statusFilter, dutyTypeFilter, empId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Build 7-day rolling calendar starting from yesterday
  const calendarDays = useMemo(() => {
    const days: Date[] = [];
    const base = new Date();
    base.setHours(0, 0, 0, 0);
    base.setDate(base.getDate() - 1);
    for (let i = 0; i < 7; i++) {
      const d = new Date(base);
      d.setDate(base.getDate() + i);
      days.push(d);
    }
    return days;
  }, []);

  const handleEmployeeChange = (newId: string) => {
    setEmpId(newId);
    setValidation(null);
    const chosen = employees.find((e) => String(e.id) === newId);
    if (chosen) {
      setBaseLobby(chosen.base_lobby);
      setSignOnStn(chosen.base_lobby);
    }
  };

  const runRulePreview = async () => {
    if (!empId || !startStr || !endStr) return;
    setCheckingRules(true);
    setError(null);
    try {
      const res = await apiRequest<RuleValidationResult>("/api/rosters/validate-preview", {
        method: "POST",
        body: JSON.stringify({
          employee_id: Number(empId),
          duty_type: dutyType,
          base_lobby: baseLobby,
          sign_on_station: signOnStn,
          sign_off_station: signOffStn,
          scheduled_start: new Date(startStr).toISOString(),
          scheduled_end: new Date(endStr).toISOString(),
        }),
      });
      setValidation(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Rule check failed.");
    } finally {
      setCheckingRules(false);
    }
  };

  const handleCreateDuty = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setSubmitting(true);
    try {
      await apiRequest<DutyRoster>("/api/rosters", {
        method: "POST",
        body: JSON.stringify({
          duty_code: dutyCode.trim(),
          employee_id: Number(empId),
          duty_type: dutyType,
          base_lobby: baseLobby.trim(),
          sign_on_station: signOnStn.trim(),
          sign_off_station: signOffStn.trim(),
          scheduled_start: new Date(startStr).toISOString(),
          scheduled_end: new Date(endStr).toISOString(),
          train_reference: trainRef.trim() || null,
          override_reason: overrideReason.trim() || null,
        }),
      });
      setSuccess(`Duty ${dutyCode} assigned to roster.`);
      setShowAssign(false);
      setValidation(null);
      setOverrideReason("");
      setDutyCode(`DEMO-${Math.floor(10000 + Math.random() * 89999)}`);
      await loadData();
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        const detail = err.detail as { validation?: RuleValidationResult } | undefined;
        if (detail?.validation) {
          setValidation(detail.validation);
        }
      } else {
        setError("Failed to create duty roster.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleSignAction = async (id: number, action: "sign-on" | "sign-off" | "cancel") => {
    setError(null);
    setSuccess(null);
    try {
      await apiRequest(`/api/rosters/${id}/${action}`, {
        method: "POST",
        body: action === "cancel" ? undefined : JSON.stringify({}),
      });
      setSuccess(`Duty #${id} ${action.replace("-", " ")} completed.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : `Failed to ${action} duty.`);
    }
  };

  const lobbies = Array.from(new Set(employees.map((e) => e.base_lobby))).sort();

  return (
    <div className="space-y-5">
      {/* Toolbar & Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={lobbyFilter}
            onChange={(e) => setLobbyFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Lobbies</option>
            {lobbies.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Statuses</option>
            <option value="SCHEDULED">Scheduled</option>
            <option value="SIGNED_ON">Signed On</option>
            <option value="COMPLETED">Completed</option>
            <option value="CANCELLED">Cancelled</option>
          </select>

          <select
            value={dutyTypeFilter}
            onChange={(e) => setDutyTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Duty Types</option>
            <option value="RUNNING">Running</option>
            <option value="SHUNTING">Shunting</option>
            <option value="STANDBY">Standby</option>
            <option value="STATION_DUTY">Station Duty</option>
            <option value="TRAINING">Training</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-300 p-0.5 bg-slate-50">
            <button
              onClick={() => setViewMode("calendar")}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium ${
                viewMode === "calendar" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              <CalendarDays className="h-3.5 w-3.5" /> 7-Day Grid
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium ${
                viewMode === "list" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              <List className="h-3.5 w-3.5" /> Table
            </button>
          </div>

          {canManage && (
            <button
              onClick={() => setShowAssign(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rail-navy text-white px-3.5 py-2 text-xs sm:text-sm font-semibold hover:bg-slate-800"
            >
              <Plus className="h-4 w-4" /> Assign Duty
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 p-3.5 text-sm text-rose-700">
          {error}
        </div>
      )}
      {success && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3.5 text-sm text-emerald-700">
          {success}
        </div>
      )}

      {/* Assign Duty Modal */}
      {showAssign && canManage && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-xl space-y-4 my-8">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h2 className="text-lg font-bold text-slate-900">Assign Crew Duty Slot</h2>
                <p className="text-xs text-slate-500">
                  Evaluates configurable HOER/rest/training rules before saving.
                </p>
              </div>
              <button
                onClick={() => setShowAssign(false)}
                className="text-slate-400 hover:text-slate-700 text-sm font-medium"
              >
                Close
              </button>
            </div>

            <form onSubmit={handleCreateDuty} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Crew Member</label>
                  <select
                    value={empId}
                    onChange={(e) => handleEmployeeChange(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>
                        {emp.employee_code} — {emp.full_name} ({emp.availability_flag})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Duty Code</label>
                  <input
                    type="text"
                    value={dutyCode}
                    onChange={(e) => setDutyCode(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Duty Type</label>
                  <select
                    value={dutyType}
                    onChange={(e) => {
                      setDutyType(e.target.value);
                      setValidation(null);
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="RUNNING">RUNNING</option>
                    <option value="SHUNTING">SHUNTING</option>
                    <option value="STANDBY">STANDBY</option>
                    <option value="STATION_DUTY">STATION_DUTY</option>
                    <option value="TRAINING">TRAINING</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Train / Ref (Demo)</label>
                  <input
                    type="text"
                    value={trainRef}
                    onChange={(e) => setTrainRef(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Sign-On Station</label>
                  <input
                    type="text"
                    value={signOnStn}
                    onChange={(e) => {
                      setSignOnStn(e.target.value);
                      setValidation(null);
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Sign-Off Station</label>
                  <input
                    type="text"
                    value={signOffStn}
                    onChange={(e) => {
                      setSignOffStn(e.target.value);
                      setValidation(null);
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Scheduled Start</label>
                  <input
                    type="datetime-local"
                    value={startStr}
                    onChange={(e) => {
                      setStartStr(e.target.value);
                      setValidation(null);
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">Scheduled End</label>
                  <input
                    type="datetime-local"
                    value={endStr}
                    onChange={(e) => {
                      setEndStr(e.target.value);
                      setValidation(null);
                    }}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    required
                  />
                </div>
              </div>

              {/* Rule Pre-Check Box */}
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-700">
                    Configurable Rule Engine Check
                  </span>
                  <button
                    type="button"
                    onClick={runRulePreview}
                    disabled={checkingRules}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    {checkingRules ? "Evaluating..." : "Run Rule Pre-Check"}
                  </button>
                </div>

                {validation && (
                  <div className="space-y-2">
                    {validation.blocks.length === 0 && validation.warnings.length === 0 && (
                      <div className="flex items-center gap-2 text-xs text-emerald-700 font-medium">
                        <CheckCircle2 className="h-4 w-4" /> All configured rules passed cleanly.
                      </div>
                    )}
                    {validation.blocks.map((b, i) => (
                      <div
                        key={i}
                        className="rounded-lg bg-rose-50 border border-rose-200 p-2.5 text-xs text-rose-800 flex items-start gap-2"
                      >
                        <ShieldAlert className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
                        <div>
                          <strong>BLOCK ({b.rule_code}):</strong> {b.message}
                        </div>
                      </div>
                    ))}
                    {validation.warnings.map((w, i) => (
                      <div
                        key={i}
                        className="rounded-lg bg-amber-50 border border-amber-200 p-2.5 text-xs text-amber-900 flex items-start gap-2"
                      >
                        <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                        <div>
                          <strong>WARNING ({w.rule_code}):</strong> {w.message}
                        </div>
                      </div>
                    ))}
                    {validation.has_warnings && !validation.has_blocks && (
                      <div>
                        <label className="block text-xs font-semibold text-amber-900 mb-1">
                          Supervisor Override Reason (Required for Warnings)
                        </label>
                        <input
                          type="text"
                          value={overrideReason}
                          onChange={(e) => setOverrideReason(e.target.value)}
                          placeholder="Document reason for proceeding with warning..."
                          className="w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-sm"
                          required
                        />
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAssign(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || Boolean(validation?.has_blocks)}
                  className="rounded-lg bg-rail-navy text-white px-4 py-2 text-sm font-semibold hover:bg-slate-800 disabled:opacity-50"
                >
                  {submitting ? "Saving..." : "Assign Duty"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Calendar or Table Content */}
      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading duty roster...</div>
      ) : viewMode === "calendar" ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-7 gap-3">
          {calendarDays.map((day) => {
            const dayStr = day.toDateString();
            const dayDuties = rosters.filter(
              (r) => new Date(r.scheduled_start).toDateString() === dayStr
            );
            const isToday = new Date().toDateString() === dayStr;
            return (
              <div
                key={dayStr}
                className={`rounded-xl border bg-white p-3 shadow-sm flex flex-col min-h-[220px] ${
                  isToday ? "border-rail-blue ring-1 ring-blue-500/20" : "border-slate-200"
                }`}
              >
                <div className="pb-2 mb-2 border-b border-slate-100 flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-800">
                    {day.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}
                  </span>
                  {isToday && <Badge variant="blue">Today</Badge>}
                </div>
                {dayDuties.length === 0 ? (
                  <div className="flex-1 flex items-center justify-center text-[11px] text-slate-400">
                    No shifts
                  </div>
                ) : (
                  <div className="space-y-2">
                    {dayDuties.map((r) => (
                      <div
                        key={r.id}
                        className="rounded-lg border border-slate-200 bg-slate-50/70 p-2 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-bold text-slate-900 truncate">{r.duty_code}</span>
                          <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
                        </div>
                        <div className="font-medium text-slate-700 truncate">{r.employee_name}</div>
                        <div className="text-[11px] text-slate-500">
                          {new Date(r.scheduled_start).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}{" "}
                          ({r.duration_hours}h) · {r.sign_on_station}→{r.sign_off_station}
                        </div>
                        {r.rule_warnings.length > 0 && (
                          <div className="text-[11px] text-amber-700 font-medium">
                            ⚠ {r.rule_warnings.length} rule warning(s)
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {rosters.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">No rosters match the current filters.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3 text-left">Duty Code</th>
                    <th className="px-4 py-3 text-left">Crew</th>
                    <th className="px-4 py-3 text-left">Route / Type</th>
                    <th className="px-4 py-3 text-left">Window</th>
                    <th className="px-4 py-3 text-left">Status & Rules</th>
                    {canManage && <th className="px-4 py-3 text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rosters.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">{r.duty_code}</div>
                        <div className="text-xs text-slate-500">{r.train_reference || r.base_lobby}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{r.employee_name}</div>
                        <div className="text-xs text-slate-500">
                          {r.employee_code} ({r.crew_category})
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        <div>
                          {r.sign_on_station} → {r.sign_off_station}
                        </div>
                        <Badge variant="slate">{r.duty_type}</Badge>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        <div>{new Date(r.scheduled_start).toLocaleString()}</div>
                        <div>
                          {r.duration_hours}h scheduled
                        </div>
                      </td>
                      <td className="px-4 py-3 space-y-1">
                        <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
                        {r.rule_warnings.length > 0 && (
                          <div>
                            <Badge variant="amber">{r.rule_warnings.length} Warning</Badge>
                          </div>
                        )}
                      </td>
                      {canManage && (
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex gap-1.5">
                            {r.status === "SCHEDULED" && (
                              <>
                                <button
                                  onClick={() => handleSignAction(r.id, "sign-on")}
                                  className="inline-flex items-center gap-1 rounded bg-emerald-600 text-white px-2 py-1 text-xs font-medium hover:bg-emerald-700"
                                >
                                  <Play className="h-3 w-3" /> Sign On
                                </button>
                                <button
                                  onClick={() => handleSignAction(r.id, "cancel")}
                                  className="inline-flex items-center gap-1 rounded bg-slate-200 text-slate-700 px-2 py-1 text-xs font-medium hover:bg-slate-300"
                                >
                                  <XCircle className="h-3 w-3" /> Cancel
                                </button>
                              </>
                            )}
                            {r.status === "SIGNED_ON" && (
                              <button
                                onClick={() => handleSignAction(r.id, "sign-off")}
                                className="inline-flex items-center gap-1 rounded bg-rail-navy text-white px-2 py-1 text-xs font-medium hover:bg-slate-800"
                              >
                                <Square className="h-3 w-3" /> Sign Off
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
