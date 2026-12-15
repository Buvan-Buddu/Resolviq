import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppLayout } from "@/layouts/AppLayout";
import { AccessDeniedPage } from "@/pages/AccessDeniedPage";
import { HomePage } from "@/pages/HomePage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { ForgotPasswordPage } from "@/pages/auth/ForgotPasswordPage";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { ResetPasswordPage } from "@/pages/auth/ResetPasswordPage";
import { RoleWorkspacePage } from "@/pages/workspaces/RoleWorkspacePage";
import { CardholderDashboardPage } from "@/pages/cardholder/CardholderDashboardPage";
import { CardsPage } from "@/pages/cardholder/CardsPage";
import { CardDetailsPage } from "@/pages/cardholder/CardDetailsPage";
import { TransactionsPage } from "@/pages/cardholder/TransactionsPage";
import { TransactionDetailsPage } from "@/pages/cardholder/TransactionDetailsPage";
import { RaiseDisputePage } from "@/pages/cardholder/RaiseDisputePage";
import { MyDisputesPage } from "@/pages/cardholder/MyDisputesPage";
import { DisputeDetailsPage } from "@/pages/cardholder/DisputeDetailsPage";
import { AnalystDashboardPage } from "@/pages/analyst/AnalystDashboardPage";
import { AnalystCaseQueuePage } from "@/pages/analyst/AnalystCaseQueuePage";
import { AnalystCaseDetailsPage } from "@/pages/analyst/AnalystCaseDetailsPage";
import { CaseInvestigationPage } from "@/pages/analyst/CaseInvestigationPage";
import { UnassignedCasesPage } from "@/pages/analyst/UnassignedCasesPage";
import { TeamWorkloadPage } from "@/pages/analyst/TeamWorkloadPage";
import { FinancialReconciliationPage } from "@/pages/financial/FinancialReconciliationPage";
import { OperationsDashboardPage } from "@/pages/operations/OperationsDashboardPage";
import { SupervisorDashboardPage } from "@/pages/supervisor/SupervisorDashboardPage";
import { NotificationsPage } from "@/pages/notifications/NotificationsPage";
import { AnalyticsDashboardPage } from "@/pages/analytics/AnalyticsDashboardPage";
import { ReportsPage } from "@/pages/reports/ReportsPage";
import { AuditLogsPage } from "@/pages/audit/AuditLogsPage";
import { ProtectedRoute } from "@/routes/ProtectedRoute";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/access-denied" element={<AccessDeniedPage />} />

        <Route element={<ProtectedRoute />}>
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
        </Route>

        <Route element={<ProtectedRoute allowedRoles={["CARDHOLDER"]} />}>
          <Route path="/cardholder" element={<CardholderDashboardPage />} />
          <Route path="/cardholder/cards" element={<CardsPage />} />
          <Route path="/cardholder/cards/:cardId" element={<CardDetailsPage />} />
          <Route path="/cardholder/transactions" element={<TransactionsPage />} />
          <Route path="/cardholder/transactions/:transactionId" element={<TransactionDetailsPage />} />
          <Route path="/cardholder/disputes" element={<MyDisputesPage />} />
          <Route path="/cardholder/disputes/new" element={<RaiseDisputePage />} />
          <Route path="/cardholder/disputes/:disputeId" element={<DisputeDetailsPage />} />
        </Route>

        <Route element={<ProtectedRoute allowedRoles={["DISPUTE_ANALYST", "DISPUTE_SUPERVISOR", "ADMINISTRATOR"]} />}>
          <Route path="/analyst" element={<AnalystDashboardPage />} />
          <Route path="/analyst/cases" element={<AnalystCaseQueuePage />} />
          <Route path="/analyst/unassigned" element={<UnassignedCasesPage />} />
          <Route path="/analyst/cases/:caseId" element={<AnalystCaseDetailsPage />} />
          <Route path="/analyst/cases/:caseId/investigate" element={<CaseInvestigationPage />} />
        </Route>

        <Route element={<ProtectedRoute allowedRoles={["DISPUTE_SUPERVISOR", "ADMINISTRATOR"]} />}>
          <Route path="/supervisor" element={<SupervisorDashboardPage />} />
          <Route path="/supervisor/workload" element={<TeamWorkloadPage />} />
        </Route>

        <Route element={<ProtectedRoute allowedRoles={["OPERATIONS_MANAGER", "ADMINISTRATOR"]} />}>
          <Route path="/operations" element={<OperationsDashboardPage />} />
          <Route path="/operations/reconciliation" element={<FinancialReconciliationPage />} />
          <Route path="/analytics" element={<AnalyticsDashboardPage />} />
          <Route path="/reports" element={<ReportsPage />} />
        </Route>

        <Route element={<ProtectedRoute allowedRoles={["DISPUTE_SUPERVISOR", "OPERATIONS_MANAGER", "ADMINISTRATOR"]} />}>
          <Route path="/audit-logs" element={<AuditLogsPage />} />
        </Route>

        <Route element={<ProtectedRoute allowedRoles={["ADMINISTRATOR"]} />}>
          <Route
            path="/admin"
            element={
              <RoleWorkspacePage
                role="ADMINISTRATOR"
                title="Administration Console"
                subtitle="User, role, and system configuration entry point."
              />
            }
          />
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
