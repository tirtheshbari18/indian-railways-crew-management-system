import React, { useCallback, useEffect, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Employee, LeaveRequest } from "../types";
import { Badge, statusVariant } from "../components/Badge";

export const LeaveManagementPage: React.FC = () => {
  const { user } = useAuth();
  const [leaves, setLeaves] = useState<LeaveRequest[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [showForm, setShowForm] = useState(false);
  const [employeeId, setEmployeeId] = useState<string>("");
  const [leaveType, setLeaveType] = useState<string>("CL");
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [reason, setReason] = useState<string>("");
  const [submitting, setSubmitting] = useState(false);

  const canReview = user?.role === "ADMIN" || user?.role === "SUPERVISOR";
  const canSubmit = user?.role !== "AUDITOR";

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
      const [lvList, empList] = await Promise.all([
        apiRequest<LeaveRequest[]>(`/api/leaves${qs}`),
        apiRequest<Employee[]>("/api/employees"),
      ]);
      setLeaves(lvList);
      setEmployees(empList);
      if (user?.employee_id) {
        setEmployeeId(String(user.employee_id));
      } else if (empList.length > 0 && !employeeId) {
        setEmployeeId(String(empList[0].id));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load leave requests.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, user, employeeId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!startDate || !endDate || reason.trim().length < 4) {
      setError("Please provide start date, end date, and a reason (min 4 characters).");
      return;
    }
    setSubmitting(true);
    try {
      await apiRequest<LeaveRequest>("/api/leaves", {
        method: "POST",
        body: JSON.stringify({
          employee_id: user?.role === "CREW" ? undefined : Number(employeeId),
          leave_type: leaveType,
          start_date: startDate,
          end_date: endDate,
          reason: reason.trim(),
        }),
      });
      setSuccess("Leave request submitted.");
      setShowForm(false);
      setReason("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit leave request.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReview = async (leaveId: number, decision: "APPROVED" | "REJECTED") => {
    setError(null);
    setSuccess(null);
    try {
      await apiRequest(`/api/leaves/${leaveId}/review`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          review_notes: `${decision} by ${user?.username}`,
        }),
      });
      setSuccess(`Leave request #${leaveId} ${decision.toLowerCase()}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to process leave decision.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <label className="text-xs font-semibold text-slate-600">Filter Status:</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>
        </div>

        {canSubmit && (
          <button
            onClick={() => setShowForm((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-rail-navy text-white px-4 py-2 text-sm font-semibold hover:bg-slate-800"
          >
            <Plus className="h-4 w-4" />
            {showForm ? "Close Form" : "Request Leave"}
          </button>
        )}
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

      {showForm && canSubmit && (
        <form
          onSubmit={handleSubmit}
          className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          {user?.role !== "CREW" && (
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Crew Member</label>
              <select
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.employee_code} — {emp.full_name}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Leave Type</label>
            <select
              value={leaveType}
              onChange={(e) => setLeaveType(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="CL">Casual Leave (CL)</option>
              <option value="LAP">Leave on Average Pay (LAP)</option>
              <option value="LHAP">Half Average Pay (LHAP)</option>
              <option value="SICK">Medical / Sick Leave</option>
              <option value="TRAINING_LEAVE">Training Deputation</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Start Date</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">End Date</label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              required
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="block text-xs font-semibold text-slate-600 mb-1">Reason</label>
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Enter leave reason..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              required
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-emerald-600 text-white px-4 py-2 text-sm font-semibold hover:bg-emerald-700 disabled:opacity-60"
            >
              {submitting ? "Submitting..." : "Submit Leave"}
            </button>
          </div>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading leave records...</div>
        ) : leaves.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No leave requests match this filter.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">Crew</th>
                  <th className="px-4 py-3 text-left">Lobby</th>
                  <th className="px-4 py-3 text-left">Type</th>
                  <th className="px-4 py-3 text-left">Dates</th>
                  <th className="px-4 py-3 text-left">Reason</th>
                  <th className="px-4 py-3 text-left">Status</th>
                  {canReview && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {leaves.map((lv) => (
                  <tr key={lv.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{lv.employee_name}</div>
                      <div className="text-xs text-slate-500">{lv.employee_code}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{lv.base_lobby}</td>
                    <td className="px-4 py-3">
                      <Badge variant="slate">{lv.leave_type}</Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {lv.start_date} → {lv.end_date} ({lv.days_count}d)
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 max-w-xs">{lv.reason}</td>
                    <td className="px-4 py-3">
                      <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
                    </td>
                    {canReview && (
                      <td className="px-4 py-3 text-right">
                        {lv.status === "PENDING" ? (
                          <div className="inline-flex gap-1.5">
                            <button
                              onClick={() => handleReview(lv.id, "APPROVED")}
                              className="inline-flex items-center gap-1 rounded-md bg-emerald-600 text-white px-2.5 py-1 text-xs font-medium hover:bg-emerald-700"
                            >
                              <Check className="h-3.5 w-3.5" /> Approve
                            </button>
                            <button
                              onClick={() => handleReview(lv.id, "REJECTED")}
                              className="inline-flex items-center gap-1 rounded-md bg-rose-600 text-white px-2.5 py-1 text-xs font-medium hover:bg-rose-700"
                            >
                              <X className="h-3.5 w-3.5" /> Reject
                            </button>
                          </div>
                        ) : (
                          <span className="text-xs text-slate-400">Reviewed</span>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
