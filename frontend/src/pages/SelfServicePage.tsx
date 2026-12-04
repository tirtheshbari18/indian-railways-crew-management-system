import React, { useCallback, useEffect, useState } from "react";
import { Award, Clock, Play, Square, UserCheck } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DutyRoster, EmployeeDetail, LeaveRequest } from "../types";
import { Badge, statusVariant } from "../components/Badge";

export const SelfServicePage: React.FC = () => {
  const { user } = useAuth();
  const [profile, setProfile] = useState<EmployeeDetail | null>(null);
  const [rosters, setRosters] = useState<DutyRoster[]>([]);
  const [leaves, setLeaves] = useState<LeaveRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [actionId, setActionId] = useState<number | null>(null);

  const loadSelfData = useCallback(async () => {
    if (!user?.employee_id) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [emp, empRosters, empLeaves] = await Promise.all([
        apiRequest<EmployeeDetail>(`/api/employees/${user.employee_id}?reveal_pii=true`),
        apiRequest<DutyRoster[]>(`/api/rosters?employee_id=${user.employee_id}`),
        apiRequest<LeaveRequest[]>(`/api/leaves?employee_id=${user.employee_id}`),
      ]);
      setProfile(emp);
      setRosters(empRosters);
      setLeaves(empLeaves);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load self-service profile.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadSelfData();
  }, [loadSelfData]);

  const handleSignOn = async (rosterId: number) => {
    setActionId(rosterId);
    setError(null);
    setSuccess(null);
    try {
      await apiRequest(`/api/rosters/${rosterId}/sign-on`, {
        method: "POST",
        body: JSON.stringify({ notes: "Signed on via Employee Self-Service Portal" }),
      });
      setSuccess("Duty Sign-On recorded successfully.");
      await loadSelfData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-On failed.");
    } finally {
      setActionId(null);
    }
  };

  const handleSignOff = async (rosterId: number) => {
    setActionId(rosterId);
    setError(null);
    setSuccess(null);
    try {
      await apiRequest(`/api/rosters/${rosterId}/sign-off`, {
        method: "POST",
        body: JSON.stringify({ notes: "Signed off via Employee Self-Service Portal" }),
      });
      setSuccess("Duty Sign-Off completed and rest clock started.");
      await loadSelfData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-Off failed.");
    } finally {
      setActionId(null);
    }
  };

  if (loading) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading your crew portal...</div>;
  }

  if (!user?.employee_id || !profile) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 text-sm text-slate-600">
        Your login account (<strong>{user?.username}</strong>, role <strong>{user?.role}</strong>) is an
        administrative/auditor account without a linked running-crew profile. Use{" "}
        <strong>Crew Directory</strong> or log in with demo crew account <code>crew_lp001</code> to
        experience the full Employee Self-Service view.
      </div>
    );
  }

  const upcomingAndActive = rosters.filter((r) => r.status === "SCHEDULED" || r.status === "SIGNED_ON");
  const history = rosters.filter((r) => r.status === "COMPLETED").slice().reverse();

  return (
    <div className="space-y-6">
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

      {/* Profile & Rest Summary */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="h-12 w-12 rounded-xl bg-rail-navy text-white flex items-center justify-center">
              <UserCheck className="h-6 w-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-slate-900">{profile.full_name}</h2>
                <Badge variant={statusVariant(profile.availability_flag)}>{profile.availability_flag}</Badge>
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                {profile.employee_code} · {profile.designation} · Base Lobby: {profile.base_lobby}
              </p>
              <p className="text-xs text-slate-500 mt-0.5">
                Contact (Unmasked for Self): {profile.phone || "N/A"} · {profile.email || "N/A"}
              </p>
            </div>
          </div>

          <div className="flex gap-4">
            <div className="rounded-lg bg-slate-50 border border-slate-200 px-4 py-2.5 text-center">
              <div className="text-[11px] uppercase text-slate-500 font-semibold">14-Day Hours</div>
              <div className="text-xl font-bold text-slate-900">{profile.hours_last_14_days}h</div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 px-4 py-2.5 text-center">
              <div className="text-[11px] uppercase text-slate-500 font-semibold">Rest Elapsed</div>
              <div className="text-xl font-bold text-slate-900">
                {profile.rest_hours_since_last_duty !== null ? `${profile.rest_hours_since_last_duty}h` : "—"}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Active & Upcoming Shifts with Self Sign-On/Off */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900 flex items-center gap-2 mb-3">
          <Clock className="h-4 w-4 text-rail-blue" />
          Assigned & Active Duties
        </h3>
        {upcomingAndActive.length === 0 ? (
          <p className="text-sm text-slate-500 py-3">No active or upcoming duties currently assigned.</p>
        ) : (
          <div className="space-y-3">
            {upcomingAndActive.map((r) => (
              <div
                key={r.id}
                className="rounded-lg border border-slate-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-sm text-slate-900">{r.duty_code}</span>
                    <Badge variant={statusVariant(r.status)}>{r.status}</Badge>
                    <Badge variant="slate">{r.duty_type}</Badge>
                    {r.rule_warnings.length > 0 && (
                      <Badge variant="amber">{r.rule_warnings.length} Rule Warning(s)</Badge>
                    )}
                  </div>
                  <div className="text-xs text-slate-600 mt-1">
                    Route/Lobby: {r.sign_on_station} → {r.sign_off_station} · Ref:{" "}
                    {r.train_reference || "N/A"}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    Scheduled: {new Date(r.scheduled_start).toLocaleString()} —{" "}
                    {new Date(r.scheduled_end).toLocaleString()} ({r.duration_hours}h)
                  </div>
                  {r.actual_sign_on && (
                    <div className="text-xs text-sky-700 mt-0.5 font-medium">
                      Signed On at: {new Date(r.actual_sign_on).toLocaleString()}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {r.status === "SCHEDULED" && (
                    <button
                      onClick={() => handleSignOn(r.id)}
                      disabled={actionId === r.id}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 text-white px-3.5 py-2 text-xs font-semibold hover:bg-emerald-700 disabled:opacity-60"
                    >
                      <Play className="h-3.5 w-3.5" />
                      {actionId === r.id ? "Signing On..." : "Sign On"}
                    </button>
                  )}
                  {r.status === "SIGNED_ON" && (
                    <button
                      onClick={() => handleSignOff(r.id)}
                      disabled={actionId === r.id}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-rail-navy text-white px-3.5 py-2 text-xs font-semibold hover:bg-slate-800 disabled:opacity-60"
                    >
                      <Square className="h-3.5 w-3.5" />
                      {actionId === r.id ? "Signing Off..." : "Sign Off"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Qualifications & Leave Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-base font-semibold text-slate-900 flex items-center gap-2 mb-3">
            <Award className="h-4 w-4 text-amber-600" />
            My Qualifications & Training Expiry
          </h3>
          <div className="divide-y divide-slate-100">
            {profile.qualifications.map((q) => (
              <div key={q.id} className="py-2.5 flex items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-medium text-slate-900">{q.title}</div>
                  <div className="text-xs text-slate-500">
                    {q.qual_type} · Code: {q.code} · Expires: {q.expires_at}
                  </div>
                </div>
                <Badge variant={statusVariant(q.status)}>{q.status}</Badge>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-base font-semibold text-slate-900 mb-3">Recent Duty History & Leaves</h3>
          {history.length === 0 ? (
            <p className="text-xs text-slate-500 mb-4">No completed duties recorded yet.</p>
          ) : (
            <div className="divide-y divide-slate-100 mb-4">
              {history.slice(0, 4).map((h) => (
                <div key={h.id} className="py-2 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-semibold text-slate-900">{h.duty_code}</span> ·{" "}
                    {h.sign_on_station}→{h.sign_off_station}
                  </div>
                  <div className="text-slate-500">{h.duration_hours}h completed</div>
                </div>
              ))}
            </div>
          )}

          <div className="border-t border-slate-200 pt-3">
            <div className="text-xs font-semibold uppercase text-slate-500 mb-2">My Leave Requests</div>
            {leaves.length === 0 ? (
              <p className="text-xs text-slate-500">No leave requests submitted.</p>
            ) : (
              <div className="space-y-2">
                {leaves.slice(0, 4).map((lv) => (
                  <div key={lv.id} className="flex items-center justify-between text-xs">
                    <span>
                      {lv.leave_type}: {lv.start_date} to {lv.end_date} ({lv.days_count}d)
                    </span>
                    <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
