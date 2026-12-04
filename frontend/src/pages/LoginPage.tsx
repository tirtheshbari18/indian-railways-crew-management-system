import React, { useEffect, useState } from "react";
import { AlertTriangle, Eye, EyeOff, KeyRound, ShieldCheck, TrainFront } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { DemoAccountInfo } from "../types";
import { Badge } from "../components/Badge";

const DEMO_PASSWORDS: Record<string, string> = {
  admin_demo: "DemoAdmin@2026",
  supervisor_ndls: "DemoSup@2026",
  crew_lp001: "DemoCrew@2026",
  crew_alp002: "DemoCrew@2026",
  auditor_demo: "DemoAudit@2026",
};

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const [username, setUsername] = useState("supervisor_ndls");
  const [password, setPassword] = useState("DemoSup@2026");
  const [showPassword, setShowPassword] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccountInfo[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<DemoAccountInfo[]>("/api/auth/demo-accounts")
      .then(setDemoAccounts)
      .catch((err) => {
        setDemoAccounts([]);
        if (err instanceof ApiError) {
          setError(`Backend connection issue: ${err.message}`);
        }
      });
  }, []);

  const performLogin = async (u: string, p: string) => {
    setError(null);
    if (!u.trim() || !p) {
      setError("Please enter both username and password.");
      return;
    }
    setSubmitting(true);
    try {
      await login(u.trim(), p);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to reach authentication service.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin(username, password);
  };

  const handleSelectAndLoginDemo = async (acc: DemoAccountInfo) => {
    const demoPass = DEMO_PASSWORDS[acc.username] || "";
    setUsername(acc.username);
    setPassword(demoPass);
    await performLogin(acc.username, demoPass);
  };

  return (
    <div className="min-h-screen bg-slate-100 flex flex-col justify-center py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl w-full mx-auto">
        <div className="mb-6 rounded-xl bg-amber-50 border border-amber-300 p-4 flex items-start gap-3 text-amber-950 text-xs sm:text-sm">
          <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <strong>Portfolio Prototype Notice:</strong> All crew profiles, lobbies, trains, and duty
            rosters in this application are synthetic demonstration data. Configurable duty/rest rules
            are illustrative only and must be reviewed against current official Indian Railways / HOER
            directives. No live railway control systems are connected.
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 bg-white rounded-2xl shadow-lg border border-slate-200 overflow-hidden">
          {/* Left Login Form */}
          <div className="p-6 sm:p-8 flex flex-col justify-center">
            <div className="flex items-center gap-3 mb-6">
              <div className="h-11 w-11 rounded-xl bg-rail-navy text-amber-300 flex items-center justify-center">
                <TrainFront className="h-6 w-6" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-slate-900">Railway Crew Management</h1>
                <p className="text-xs text-slate-500">Roster & Duty-Record Prototype (RCMS)</p>
              </div>
            </div>

            {error && (
              <div className="mb-4 rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                  Username
                </label>
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:border-rail-blue focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  placeholder="e.g. supervisor_ndls"
                  autoComplete="off"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 pl-3.5 pr-10 py-2.5 text-sm focus:border-rail-blue focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                    placeholder="Enter demo password"
                    autoComplete="off"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-600 p-0.5"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full flex items-center justify-center gap-2 rounded-lg bg-rail-navy text-white px-4 py-2.5 text-sm font-semibold hover:bg-slate-800 disabled:opacity-60 transition"
              >
                <KeyRound className="h-4 w-4" />
                {submitting ? "Signing in..." : "Sign In to RCMS"}
              </button>
            </form>
          </div>

          {/* Right Demo Accounts Panel */}
          <div className="bg-slate-900 text-slate-100 p-6 sm:p-8 flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 text-amber-300 text-xs font-semibold uppercase tracking-wider mb-2">
                <ShieldCheck className="h-4 w-4" />
                Demo Role Accounts (One-Click Sign In)
              </div>
              <p className="text-xs text-slate-300 mb-4">
                Click any role card below to sign in directly and inspect role-based access control
                and personal-data protections.
              </p>

              <div className="space-y-2.5">
                {demoAccounts.map((acc) => (
                  <button
                    key={acc.username}
                    type="button"
                    disabled={submitting}
                    onClick={() => handleSelectAndLoginDemo(acc)}
                    className={`w-full text-left rounded-xl p-3 border transition disabled:opacity-60 ${
                      username === acc.username
                        ? "border-amber-400 bg-slate-800"
                        : "border-slate-700 bg-slate-800/50 hover:bg-slate-800"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm text-white">{acc.full_name}</span>
                      <Badge variant="amber">{acc.role}</Badge>
                    </div>
                    <div className="text-xs text-slate-300 mt-1">{acc.description}</div>
                    <div className="text-[11px] text-slate-400 mt-1.5 font-mono flex items-center justify-between">
                      <span>
                        user: {acc.username} | pass: {DEMO_PASSWORDS[acc.username]}
                      </span>
                      <span className="text-amber-300 font-sans font-semibold">Click to Sign In →</span>
                    </div>
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-6 pt-4 border-t border-slate-800 text-[11px] text-slate-400">
              All login attempts, PII disclosures, rule overrides, and sign-on/off actions are recorded in
              the immutable audit trail.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
