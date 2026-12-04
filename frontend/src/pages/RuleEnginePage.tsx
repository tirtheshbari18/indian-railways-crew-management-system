import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Save, ShieldCheck } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { RuleConfig } from "../types";
import { Badge, statusVariant } from "../components/Badge";

export const RuleEnginePage: React.FC = () => {
  const { user } = useAuth();
  const [rules, setRules] = useState<RuleConfig[]>([]);
  const [drafts, setDrafts] = useState<Record<string, Partial<RuleConfig>>>({});
  const [loading, setLoading] = useState(true);
  const [savingCode, setSavingCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const isAdmin = user?.role === "ADMIN";

  const loadRules = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await apiRequest<RuleConfig[]>("/api/rules");
      setRules(list);
      const initDrafts: Record<string, Partial<RuleConfig>> = {};
      for (const r of list) {
        initDrafts[r.code] = {
          threshold_value: r.threshold_value,
          severity: r.severity,
          is_enabled: r.is_enabled,
          official_review_note: r.official_review_note,
        };
      }
      setDrafts(initDrafts);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load rule configurations.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRules();
  }, [loadRules]);

  const updateDraft = (code: string, patch: Partial<RuleConfig>) => {
    setDrafts((prev) => ({
      ...prev,
      [code]: { ...prev[code], ...patch },
    }));
  };

  const handleSave = async (code: string) => {
    setSavingCode(code);
    setError(null);
    setSuccess(null);
    try {
      const payload = drafts[code];
      await apiRequest<RuleConfig>(`/api/rules/${code}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setSuccess(`Rule '${code}' updated and logged to audit trail.`);
      await loadRules();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save rule.");
    } finally {
      setSavingCode(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="rounded-xl bg-amber-50 border border-amber-300 p-4 flex items-start gap-3 text-xs sm:text-sm text-amber-950">
        <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
        <div>
          <strong>Regulatory Review Required:</strong> All duty-hour limits, rest periods, night-duty
          caps, and medical/training gates below are <strong>configurable prototype parameters</strong>.
          They must be reviewed and aligned with current official Indian Railways Hours of Employment
          Regulations (HOER) and Railway Board circulars before any operational reliance.
        </div>
      </div>

      {!isAdmin && (
        <div className="rounded-xl bg-slate-100 border border-slate-200 p-3.5 text-xs text-slate-700 flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-slate-500" />
          Read-only view for role <strong>{user?.role}</strong>. Only <strong>ADMIN</strong> users can
          modify rule thresholds or severities.
        </div>
      )}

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

      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading rule engine...</div>
      ) : (
        <div className="space-y-4">
          {rules.map((rule) => {
            const d = drafts[rule.code] || rule;
            return (
              <div key={rule.code} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-semibold text-slate-900">{rule.name}</h3>
                      <Badge variant={statusVariant(d.severity || rule.severity)}>
                        {d.severity || rule.severity}
                      </Badge>
                      <Badge variant={d.is_enabled ? "green" : "slate"}>
                        {d.is_enabled ? "ENABLED" : "DISABLED"}
                      </Badge>
                    </div>
                    <div className="text-xs font-mono text-slate-500 mt-0.5">{rule.code}</div>
                    <p className="text-xs text-slate-600 mt-1">{rule.description}</p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 pt-2 border-t border-slate-100">
                  <div>
                    <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">
                      Threshold ({rule.unit})
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      min="0"
                      disabled={!isAdmin}
                      value={d.threshold_value ?? rule.threshold_value}
                      onChange={(e) => updateDraft(rule.code, { threshold_value: Number(e.target.value) })}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">
                      Severity
                    </label>
                    <select
                      disabled={!isAdmin}
                      value={d.severity ?? rule.severity}
                      onChange={(e) =>
                        updateDraft(rule.code, { severity: e.target.value as "WARNING" | "BLOCK" })
                      }
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white disabled:bg-slate-100"
                    >
                      <option value="WARNING">WARNING (Requires Override Reason)</option>
                      <option value="BLOCK">BLOCK (Hard Prevent)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">
                      Rule Active
                    </label>
                    <label className="inline-flex items-center gap-2 mt-1.5 text-sm text-slate-700">
                      <input
                        type="checkbox"
                        disabled={!isAdmin}
                        checked={Boolean(d.is_enabled)}
                        onChange={(e) => updateDraft(rule.code, { is_enabled: e.target.checked })}
                        className="h-4 w-4 rounded border-slate-300"
                      />
                      Enabled
                    </label>
                  </div>
                  <div className="flex items-end justify-end">
                    {isAdmin && (
                      <button
                        onClick={() => handleSave(rule.code)}
                        disabled={savingCode === rule.code}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-rail-navy text-white px-4 py-2 text-xs font-semibold hover:bg-slate-800 disabled:opacity-60"
                      >
                        <Save className="h-3.5 w-3.5" />
                        {savingCode === rule.code ? "Saving..." : "Save Rule"}
                      </button>
                    )}
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">
                    Official Review Note
                  </label>
                  <input
                    type="text"
                    disabled={!isAdmin}
                    value={d.official_review_note ?? rule.official_review_note}
                    onChange={(e) => updateDraft(rule.code, { official_review_note: e.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-700 disabled:bg-slate-100"
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
