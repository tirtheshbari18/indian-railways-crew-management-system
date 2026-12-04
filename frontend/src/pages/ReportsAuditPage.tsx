import React, { useCallback, useEffect, useState } from "react";
import { Download, FileSpreadsheet, History, Upload } from "lucide-react";
import { apiRequest, ApiError, downloadCsvFile } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  AuditLog,
  CrewHoursReportRow,
  ImportResult,
  TrainingComplianceRow,
} from "../types";
import { Badge, statusVariant } from "../components/Badge";

export const ReportsAuditPage: React.FC = () => {
  const { user } = useAuth();
  const [activeSubTab, setActiveSubTab] = useState<"hours" | "compliance" | "audit" | "import">("hours");
  const [hoursRows, setHoursRows] = useState<CrewHoursReportRow[]>([]);
  const [complianceRows, setComplianceRows] = useState<TrainingComplianceRow[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [actionFilter, setActionFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Import state
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);

  const canImport = user?.role === "ADMIN" || user?.role === "SUPERVISOR";

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const auditQs = actionFilter ? `?action=${encodeURIComponent(actionFilter)}` : "";
      const [hrs, comp, logs] = await Promise.all([
        apiRequest<CrewHoursReportRow[]>("/api/reports/crew-hours"),
        apiRequest<TrainingComplianceRow[]>("/api/reports/training-compliance"),
        apiRequest<AuditLog[]>(`/api/audit-logs${auditQs}`),
      ]);
      setHoursRows(hrs);
      setComplianceRows(comp);
      setAuditLogs(logs);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load reports.");
    } finally {
      setLoading(false);
    }
  }, [actionFilter]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleDownload = async (path: string, filename: string) => {
    setError(null);
    try {
      await downloadCsvFile(path, filename);
      setSuccess(`Downloaded ${filename}.`);
      await loadReports();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "CSV export failed.");
    }
  };

  const handleImportSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) {
      setError("Select a .csv or .json file first.");
      return;
    }
    setImporting(true);
    setError(null);
    setSuccess(null);
    setImportResult(null);
    try {
      const formData = new FormData();
      formData.append("file", importFile);
      const res = await apiRequest<ImportResult>("/api/reports/import/employees", {
        method: "POST",
        body: formData,
      });
      setImportResult(res);
      setSuccess(`Import finished: ${res.created_count} created, ${res.skipped_count} skipped.`);
      await loadReports();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Bulk import failed.");
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: "hours", label: "Crew Hours Report" },
            { id: "compliance", label: "Training & Medical Expiry" },
            { id: "audit", label: "Audit Trail" },
            ...(canImport ? [{ id: "import", label: "Bulk CSV/JSON Import" }] : []),
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveSubTab(tab.id as typeof activeSubTab)}
              className={`px-3.5 py-1.5 rounded-lg text-xs sm:text-sm font-semibold transition ${
                activeSubTab === tab.id
                  ? "bg-rail-navy text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => handleDownload("/api/reports/export/crew-hours.csv", "rcms_demo_crew_hours.csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" /> Export Hours CSV
          </button>
          <button
            onClick={() => handleDownload("/api/reports/export/rosters.csv", "rcms_demo_rosters.csv")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" /> Export Rosters CSV
          </button>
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

      {loading && activeSubTab !== "import" ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading report data...</div>
      ) : activeSubTab === "hours" ? (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 text-left">Employee</th>
                <th className="px-4 py-3 text-left">Lobby</th>
                <th className="px-4 py-3 text-right">Completed</th>
                <th className="px-4 py-3 text-right">Scheduled</th>
                <th className="px-4 py-3 text-right">Total Hours</th>
                <th className="px-4 py-3 text-right">14-Day Hours</th>
                <th className="px-4 py-3 text-right">Rule Warnings</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {hoursRows.map((row) => (
                <tr key={row.employee_id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{row.full_name}</div>
                    <div className="text-xs text-slate-500">
                      {row.employee_code} ({row.crew_category})
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{row.base_lobby}</td>
                  <td className="px-4 py-3 text-right">{row.completed_duties}</td>
                  <td className="px-4 py-3 text-right">{row.scheduled_duties}</td>
                  <td className="px-4 py-3 text-right font-medium">{row.total_duty_hours}h</td>
                  <td className="px-4 py-3 text-right">
                    <span className={row.hours_last_14_days > 104 ? "text-amber-700 font-bold" : ""}>
                      {row.hours_last_14_days}h
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {row.warning_duties_count > 0 ? (
                      <Badge variant="amber">{row.warning_duties_count}</Badge>
                    ) : (
                      <span className="text-slate-400">0</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : activeSubTab === "compliance" ? (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3 text-left">Employee</th>
                <th className="px-4 py-3 text-left">Lobby</th>
                <th className="px-4 py-3 text-left">Qualification</th>
                <th className="px-4 py-3 text-left">Expires</th>
                <th className="px-4 py-3 text-left">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {complianceRows.map((c, idx) => (
                <tr key={`${c.employee_id}-${c.code}-${idx}`} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{c.full_name}</div>
                    <div className="text-xs text-slate-500">{c.employee_code}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{c.base_lobby}</td>
                  <td className="px-4 py-3">
                    <div className="text-sm text-slate-900">{c.title}</div>
                    <div className="text-xs text-slate-500">
                      {c.qual_type} · {c.code}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {c.expires_at} ({c.days_remaining}d)
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={statusVariant(c.status)}>{c.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : activeSubTab === "audit" ? (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              placeholder="Filter by action (e.g. SIGN_ON, RULE_UPDATE, PII_REVEAL)..."
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm w-full max-w-sm"
            />
          </div>
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">Timestamp (UTC)</th>
                  <th className="px-4 py-3 text-left">Actor</th>
                  <th className="px-4 py-3 text-left">Action</th>
                  <th className="px-4 py-3 text-left">Entity</th>
                  <th className="px-4 py-3 text-left">Summary</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 text-slate-500 whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="font-semibold text-slate-800">{log.actor_username}</span>{" "}
                      <Badge variant="slate">{log.actor_role}</Badge>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-800">{log.action}</td>
                    <td className="px-4 py-2.5 text-slate-600">
                      {log.entity_type} {log.entity_id ? `#${log.entity_id}` : ""}
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">{log.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Bulk Employee Import (CSV or JSON)
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Required columns/keys: <code>employee_code</code>, <code>full_name</code>,{" "}
              <code>designation</code>, <code>crew_category</code> (LP/ALP/GUARD/CONTROLLER),{" "}
              <code>base_lobby</code>, <code>division_code</code>. Sample templates are available in{" "}
              <code>data/templates/</code>.
            </p>
          </div>

          <form onSubmit={handleImportSubmit} className="flex flex-wrap items-center gap-3">
            <input
              type="file"
              accept=".csv,.json"
              onChange={(e) => setImportFile(e.target.files?.[0] || null)}
              className="text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-xs file:font-semibold hover:file:bg-slate-200"
            />
            <button
              type="submit"
              disabled={importing}
              className="inline-flex items-center gap-1.5 rounded-lg bg-rail-navy text-white px-4 py-2 text-xs font-semibold hover:bg-slate-800 disabled:opacity-60"
            >
              <Upload className="h-3.5 w-3.5" />
              {importing ? "Importing..." : "Upload & Import"}
            </button>
          </form>

          {importResult && (
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-4 text-xs space-y-1.5">
              <div>
                <strong>Created:</strong> {importResult.created_count} | <strong>Skipped:</strong>{" "}
                {importResult.skipped_count}
              </div>
              {importResult.errors.length > 0 && (
                <ul className="list-disc pl-5 text-rose-700 space-y-0.5">
                  {importResult.errors.map((err, i) => (
                    <li key={i}>{err}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
