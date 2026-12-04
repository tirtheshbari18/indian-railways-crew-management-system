import React, { useCallback, useEffect, useState } from "react";
import { Eye, EyeOff, Plus, Search, Trash2, UserPlus, X } from "lucide-react";
import { apiRequest, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Employee, EmployeeDetail } from "../types";
import { Badge, statusVariant } from "../components/Badge";

export const CrewDirectoryPage: React.FC = () => {
  const { user } = useAuth();
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [search, setSearch] = useState("");
  const [lobbyFilter, setLobbyFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [availabilityFilter, setAvailabilityFilter] = useState("");
  const [revealPii, setRevealPii] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Selected detail drawer
  const [selectedEmp, setSelectedEmp] = useState<EmployeeDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // Add Crew Modal
  const [showAddCrew, setShowAddCrew] = useState(false);
  const [newCode, setNewCode] = useState("");
  const [newName, setNewName] = useState("");
  const [newDesignation, setNewDesignation] = useState("Assistant Loco Pilot");
  const [newCategory, setNewCategory] = useState("ALP");
  const [newLobby, setNewLobby] = useState("NDLS-DEMO");
  const [newDivision, setNewDivision] = useState("DLI-DEMO");
  const [newTraction, setNewTraction] = useState("ELECTRIC");
  const [newPhone, setNewPhone] = useState("");
  const [newEmail, setNewEmail] = useState("");

  // Add Qualification Modal inside Detail Drawer
  const [qualType, setQualType] = useState("TRACTION");
  const [qualTitle, setQualTitle] = useState("");
  const [qualCode, setQualCode] = useState("");
  const [qualIssued, setQualIssued] = useState(() => new Date().toISOString().slice(0, 10));
  const [qualExpires, setQualExpires] = useState(() => {
    const d = new Date(Date.now() + 365 * 24 * 3600 * 1000);
    return d.toISOString().slice(0, 10);
  });

  const canManage = user?.role === "ADMIN" || user?.role === "SUPERVISOR";

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (lobbyFilter) params.set("base_lobby", lobbyFilter);
      if (categoryFilter) params.set("crew_category", categoryFilter);
      if (availabilityFilter) params.set("availability", availabilityFilter);
      if (revealPii && canManage) params.set("reveal_pii", "true");
      const qs = params.toString() ? `?${params.toString()}` : "";
      const list = await apiRequest<Employee[]>(`/api/employees${qs}`);
      setEmployees(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load crew directory.");
    } finally {
      setLoading(false);
    }
  }, [search, lobbyFilter, categoryFilter, availabilityFilter, revealPii, canManage]);

  useEffect(() => {
    loadEmployees();
  }, [loadEmployees]);

  const openDetail = async (id: number) => {
    setDetailLoading(true);
    setError(null);
    try {
      const canSelfOrMgr = canManage || user?.employee_id === id;
      const qs = canSelfOrMgr && revealPii ? "?reveal_pii=true" : "";
      const detail = await apiRequest<EmployeeDetail>(`/api/employees/${id}${qs}`);
      setSelectedEmp(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load crew profile.");
    } finally {
      setDetailLoading(false);
    }
  };

  const handleCreateCrew = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    try {
      await apiRequest("/api/employees", {
        method: "POST",
        body: JSON.stringify({
          employee_code: newCode.trim(),
          full_name: newName.trim(),
          designation: newDesignation.trim(),
          crew_category: newCategory,
          base_lobby: newLobby.trim(),
          division_code: newDivision.trim(),
          traction_badge: newTraction,
          medical_category: "A1",
          phone: newPhone.trim() || null,
          email: newEmail.trim() || null,
        }),
      });
      setSuccess(`Crew member ${newCode.toUpperCase()} created.`);
      setShowAddCrew(false);
      setNewCode("");
      setNewName("");
      await loadEmployees();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create crew member.");
    }
  };

  const handleAddQualification = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEmp) return;
    setError(null);
    setSuccess(null);
    try {
      await apiRequest(`/api/employees/${selectedEmp.id}/qualifications`, {
        method: "POST",
        body: JSON.stringify({
          qual_type: qualType,
          title: qualTitle.trim(),
          code: qualCode.trim(),
          issued_at: qualIssued,
          expires_at: qualExpires,
        }),
      });
      setQualTitle("");
      setQualCode("");
      setSuccess("Qualification added.");
      await openDetail(selectedEmp.id);
      await loadEmployees();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add qualification.");
    }
  };

  const handleDeleteQualification = async (qualId: number) => {
    if (!selectedEmp) return;
    try {
      await apiRequest(`/api/employees/${selectedEmp.id}/qualifications/${qualId}`, {
        method: "DELETE",
      });
      setSuccess("Qualification removed.");
      await openDetail(selectedEmp.id);
      await loadEmployees();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete qualification.");
    }
  };

  return (
    <div className="space-y-5">
      {/* Filter Bar */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="relative min-w-[200px] flex-1 max-w-xs">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, code, designation..."
              className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-1.5 text-sm"
            />
          </div>

          <select
            value={lobbyFilter}
            onChange={(e) => setLobbyFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Lobbies</option>
            <option value="NDLS-DEMO">NDLS-DEMO</option>
            <option value="BCT-DEMO">BCT-DEMO</option>
            <option value="HWH-DEMO">HWH-DEMO</option>
            <option value="SBC-DEMO">SBC-DEMO</option>
          </select>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Categories</option>
            <option value="LP">Loco Pilot (LP)</option>
            <option value="ALP">Asst. Loco Pilot (ALP)</option>
            <option value="GUARD">Train Manager (GUARD)</option>
            <option value="CONTROLLER">Controller</option>
          </select>

          <select
            value={availabilityFilter}
            onChange={(e) => setAvailabilityFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
          >
            <option value="">All Availability</option>
            <option value="AVAILABLE">Available</option>
            <option value="ON_DUTY">On Duty</option>
            <option value="IN_REST">In Rest</option>
            <option value="ON_LEAVE">On Leave</option>
            <option value="TRAINING_HOLD">Training Hold</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          {canManage && (
            <>
              <button
                onClick={() => setRevealPii((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold ${
                  revealPii
                    ? "border-amber-400 bg-amber-50 text-amber-900"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
                title="Unmasking personal contact info is audit-logged"
              >
                {revealPii ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                {revealPii ? "Mask PII" : "Reveal Contact (Audited)"}
              </button>

              <button
                onClick={() => setShowAddCrew(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-rail-navy text-white px-3.5 py-2 text-xs sm:text-sm font-semibold hover:bg-slate-800"
              >
                <UserPlus className="h-4 w-4" /> Add Crew
              </button>
            </>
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

      {/* Crew Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading crew directory...</div>
        ) : employees.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No crew profiles match these filters.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3 text-left">Employee</th>
                  <th className="px-4 py-3 text-left">Lobby / Traction</th>
                  <th className="px-4 py-3 text-left">Availability</th>
                  <th className="px-4 py-3 text-left">14d Hours / Rest</th>
                  <th className="px-4 py-3 text-left">Contact (PII Policy)</th>
                  <th className="px-4 py-3 text-right">Profile</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {employees.map((emp) => (
                  <tr key={emp.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{emp.full_name}</div>
                      <div className="text-xs text-slate-500">
                        {emp.employee_code} · {emp.designation}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      <div className="font-medium">{emp.base_lobby}</div>
                      <div className="text-slate-500">
                        {emp.traction_badge} · Med {emp.medical_category}
                      </div>
                    </td>
                    <td className="px-4 py-3 space-y-1">
                      <Badge variant={statusVariant(emp.availability_flag)}>{emp.availability_flag}</Badge>
                      {emp.expired_qualifications_count > 0 && (
                        <div>
                          <Badge variant="red">{emp.expired_qualifications_count} Expired Qual</Badge>
                        </div>
                      )}
                      {emp.expiring_qualifications_count > 0 && (
                        <div>
                          <Badge variant="amber">{emp.expiring_qualifications_count} Expiring</Badge>
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      <div>{emp.hours_last_14_days}h / 14d</div>
                      <div className="text-slate-500">
                        Rest: {emp.rest_hours_since_last_duty !== null ? `${emp.rest_hours_since_last_duty}h` : "—"}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <div>{emp.phone || "—"}</div>
                      <div className="text-slate-400 truncate max-w-[180px]">{emp.email || "—"}</div>
                      {emp.pii_masked && (
                        <span className="text-[10px] uppercase tracking-wider text-amber-700 font-semibold">
                          Masked
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => openDetail(emp.id)}
                        className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add Crew Modal */}
      {showAddCrew && canManage && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h2 className="text-lg font-bold text-slate-900">Add Demo Crew Member</h2>
              <button onClick={() => setShowAddCrew(false)} className="text-slate-400 hover:text-slate-700">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateCrew} className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Employee Code</label>
                <input
                  value={newCode}
                  onChange={(e) => setNewCode(e.target.value)}
                  placeholder="DEMO-LP-020"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
                <input
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="Demo Crew Name"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Category</label>
                <select
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="LP">LP</option>
                  <option value="ALP">ALP</option>
                  <option value="GUARD">GUARD</option>
                  <option value="CONTROLLER">CONTROLLER</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Designation</label>
                <input
                  value={newDesignation}
                  onChange={(e) => setNewDesignation(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Base Lobby</label>
                <input
                  value={newLobby}
                  onChange={(e) => setNewLobby(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Division</label>
                <input
                  value={newDivision}
                  onChange={(e) => setNewDivision(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Traction</label>
                <select
                  value={newTraction}
                  onChange={(e) => setNewTraction(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="ELECTRIC">ELECTRIC</option>
                  <option value="DIESEL">DIESEL</option>
                  <option value="DUAL">DUAL</option>
                  <option value="NA">NA</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Phone (Demo)</label>
                <input
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value)}
                  placeholder="+91-9800000000"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">Email (Demo)</label>
                <input
                  type="email"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="demo.crew@railcrew-proto.local"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAddCrew(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-rail-navy text-white px-4 py-2 text-sm font-semibold hover:bg-slate-800"
                >
                  Create Profile
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Crew Detail Modal */}
      {(selectedEmp || detailLoading) && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-xl space-y-5 my-8">
            {detailLoading || !selectedEmp ? (
              <div className="p-6 text-center text-sm text-slate-500">Loading crew details...</div>
            ) : (
              <>
                <div className="flex items-start justify-between border-b border-slate-200 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-lg font-bold text-slate-900">{selectedEmp.full_name}</h2>
                      <Badge variant={statusVariant(selectedEmp.availability_flag)}>
                        {selectedEmp.availability_flag}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {selectedEmp.employee_code} · {selectedEmp.designation} · {selectedEmp.base_lobby}
                    </p>
                  </div>
                  <button
                    onClick={() => setSelectedEmp(null)}
                    className="text-slate-400 hover:text-slate-700"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs bg-slate-50 p-3.5 rounded-xl border border-slate-200">
                  <div>
                    <span className="text-slate-500 block">Phone</span>
                    <span className="font-medium text-slate-900">{selectedEmp.phone || "N/A"}</span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Email</span>
                    <span className="font-medium text-slate-900">{selectedEmp.email || "N/A"}</span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Emergency Contact</span>
                    <span className="font-medium text-slate-900">
                      {selectedEmp.emergency_contact || "N/A"}
                    </span>
                  </div>
                </div>

                <div>
                  <h3 className="text-sm font-semibold text-slate-900 mb-2">
                    Qualifications & Training Expiry ({selectedEmp.qualifications.length})
                  </h3>
                  {selectedEmp.qualifications.length === 0 ? (
                    <p className="text-xs text-slate-500">No qualifications recorded.</p>
                  ) : (
                    <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
                      {selectedEmp.qualifications.map((q) => (
                        <div key={q.id} className="p-3 flex items-center justify-between gap-2 text-xs">
                          <div>
                            <div className="font-semibold text-slate-900">{q.title}</div>
                            <div className="text-slate-500">
                              {q.qual_type} · {q.code} · Expires {q.expires_at} ({q.days_remaining}d)
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <Badge variant={statusVariant(q.status)}>{q.status}</Badge>
                            {canManage && (
                              <button
                                onClick={() => handleDeleteQualification(q.id)}
                                className="text-slate-400 hover:text-rose-600 p-1"
                                title="Delete qualification"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {canManage && (
                  <form
                    onSubmit={handleAddQualification}
                    className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2.5"
                  >
                    <div className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                      <Plus className="h-3.5 w-3.5" /> Add Qualification / Training Certificate
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <select
                        value={qualType}
                        onChange={(e) => setQualType(e.target.value)}
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      >
                        <option value="TRACTION">TRACTION</option>
                        <option value="ROUTE_LRD">ROUTE_LRD</option>
                        <option value="MEDICAL_PME">MEDICAL_PME</option>
                        <option value="SAFETY_REFRESHER">SAFETY_REFRESHER</option>
                        <option value="SIGNALLING">SIGNALLING</option>
                      </select>
                      <input
                        value={qualCode}
                        onChange={(e) => setQualCode(e.target.value)}
                        placeholder="Cert Code (e.g. LRD-AGC-01)"
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        required
                      />
                      <input
                        value={qualTitle}
                        onChange={(e) => setQualTitle(e.target.value)}
                        placeholder="Certificate Title"
                        className="sm:col-span-2 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        required
                      />
                      <div>
                        <label className="text-[10px] text-slate-500">Issued Date</label>
                        <input
                          type="date"
                          value={qualIssued}
                          onChange={(e) => setQualIssued(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                          required
                        />
                      </div>
                      <div>
                        <label className="text-[10px] text-slate-500">Expiry Date</label>
                        <input
                          type="date"
                          value={qualExpires}
                          onChange={(e) => setQualExpires(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                          required
                        />
                      </div>
                    </div>
                    <button
                      type="submit"
                      className="rounded-lg bg-rail-navy text-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-800"
                    >
                      Save Qualification
                    </button>
                  </form>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
