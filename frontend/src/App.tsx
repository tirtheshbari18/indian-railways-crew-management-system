import React, { useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Layout, type NavTab } from "./components/Layout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { SelfServicePage } from "./pages/SelfServicePage";
import { RosterCalendarPage } from "./pages/RosterCalendarPage";
import { CrewDirectoryPage } from "./pages/CrewDirectoryPage";
import { LeaveManagementPage } from "./pages/LeaveManagementPage";
import { RuleEnginePage } from "./pages/RuleEnginePage";
import { ReportsAuditPage } from "./pages/ReportsAuditPage";

const AppShell: React.FC = () => {
  const { user, loading } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");

  useEffect(() => {
    if (user?.role === "CREW") {
      setActiveTab("self-service");
    } else if (user) {
      setActiveTab("dashboard");
    }
  }, [user]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-600">
        Restoring RCMS session...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Layout activeTab={activeTab} onNavigate={setActiveTab}>
      {activeTab === "dashboard" && <DashboardPage onNavigate={setActiveTab} />}
      {activeTab === "self-service" && <SelfServicePage />}
      {activeTab === "roster" && <RosterCalendarPage />}
      {activeTab === "crew" && <CrewDirectoryPage />}
      {activeTab === "leaves" && <LeaveManagementPage />}
      {activeTab === "rules" && <RuleEnginePage />}
      {activeTab === "reports" && <ReportsAuditPage />}
    </Layout>
  );
};

export const App: React.FC = () => (
  <AuthProvider>
    <AppShell />
  </AuthProvider>
);

export default App;
