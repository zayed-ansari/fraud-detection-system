import type { ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { BankProvider, useBank } from '@/src/context/BankContext';
import { LoginPage } from '@/src/pages/LoginPage';
import { RegisterPage } from '@/src/pages/RegisterPage';
import { AccountOverviewPage } from '@/src/pages/customer/AccountOverviewPage';
import { UpiTransferPage } from '@/src/pages/customer/UpiTransferPage';
import { AtmSimulatorPage } from '@/src/pages/customer/AtmSimulatorPage';
import { TransactionHistoryPage } from '@/src/pages/customer/TransactionHistoryPage';
import { TransactionReceiptPage } from '@/src/pages/customer/TransactionReceiptPage';
import { NotificationCentrePage } from '@/src/pages/customer/NotificationCentrePage';
import { VerificationQueuePage } from '@/src/pages/customer/VerificationQueuePage';
import { AccountSettingsPage } from '@/src/pages/customer/AccountSettingsPage';
import { LiveMonitorPage } from '@/src/pages/admin/LiveMonitorPage';
import { ReviewQueuePage } from '@/src/pages/admin/ReviewQueuePage';
import { DecisionAuditPage } from '@/src/pages/admin/DecisionAuditPage';

function Guard({ role, children }: { role: 'customer' | 'admin'; children: ReactNode }) {
  const { user, loading } = useBank();
  if (loading) return <div className="p-8">Checking session…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== role) return <Navigate to={user.role === 'admin' ? '/admin/live-monitor' : '/customer/overview'} replace />;
  return children;
}

export default function App() {
  return (
    <BankProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          {/* Customer Portal Routes */}
          <Route path="/customer" element={<Navigate to="/customer/overview" replace />} />
          <Route path="/customer/overview" element={<Guard role="customer"><AccountOverviewPage /></Guard>} />
          <Route path="/customer/upi-transfer" element={<Guard role="customer"><UpiTransferPage /></Guard>} />
          <Route path="/customer/atm-simulator" element={<Guard role="customer"><AtmSimulatorPage /></Guard>} />
          <Route path="/customer/history" element={<Guard role="customer"><TransactionHistoryPage /></Guard>} />
          <Route path="/customer/transactions/:id" element={<Guard role="customer"><TransactionReceiptPage /></Guard>} />
          <Route path="/customer/notifications" element={<Guard role="customer"><NotificationCentrePage /></Guard>} />
          <Route path="/customer/verification" element={<Guard role="customer"><VerificationQueuePage /></Guard>} />
          <Route path="/customer/settings" element={<Guard role="customer"><AccountSettingsPage /></Guard>} />

          {/* Fraud RiskOps Admin Routes */}
          <Route path="/admin" element={<Navigate to="/admin/review-queue" replace />} />
          <Route path="/admin/live-monitor" element={<Guard role="admin"><LiveMonitorPage /></Guard>} />
          <Route path="/admin/review-queue" element={<Guard role="admin"><ReviewQueuePage /></Guard>} />
          <Route path="/admin/decision-audit" element={<Guard role="admin"><DecisionAuditPage /></Guard>} />

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </BankProvider>
  );
}
