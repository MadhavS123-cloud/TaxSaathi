import { lazy, Suspense, useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import AppLayout from './components/layout/AppLayout';
import CustomCursor from './components/ui/CustomCursor';
import { ensureAccessToken, isAuthenticated } from './lib/api';

import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import Cases from './pages/Cases';
import UploadPage from './pages/UploadPage';
import InvoiceReviewPage from './pages/InvoiceReviewPage';
import Reconciliation from './pages/Reconciliation';
import ItcCheck from './pages/ItcCheck';
import Deadlines from './pages/Deadlines';
import AskData from './pages/AskData';
import Advisory from './pages/Advisory';
import NoticeReply from './pages/NoticeReply';
import Drafts from './pages/Drafts';
import AuditLog from './pages/AuditLog';
import ReviewApprove from './pages/ReviewApprove';
import NotFoundPage, { DeskNotFound } from './pages/NotFoundPage';

const Landing = lazy(() => import('./pages/LandingPage'));

/**
 * ProtectedRoute — guards all /app/* routes.
 *
 * Session cookie for a fast check, then silent refresh of the in-memory access token.
 */
function ProtectedRoute({ children }) {
  const [state, setState] = useState(() => (isAuthenticated() ? 'checking' : 'guest'));

  useEffect(() => {
    let cancelled = false;
    ensureAccessToken().then((token) => {
      if (!cancelled) setState(token ? 'ok' : 'guest');
    });
    return () => {
      cancelled = true;
    };
  }, []);

  if (state === 'checking') return null;
  if (state !== 'ok') return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function App() {
  return (
    <BrowserRouter>
      <CustomCursor />
      <Routes>
        <Route
          path="/"
          element={
            <Suspense fallback={null}>
              <Landing />
            </Suspense>
          }
        />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<Navigate to="/app/dashboard" replace />} />

        <Route
          path="/app"
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="cases" element={<Cases />} />
          <Route path="cases/:caseId/upload" element={<UploadPage />} />
          <Route path="cases/:caseId/invoices/:invoiceId/review" element={<InvoiceReviewPage />} />
          {/* /app/extract — standalone upload page; prompts user to pick a case */}
          <Route path="extract" element={<UploadPage />} />
          <Route path="reconcile" element={<Reconciliation />} />
          <Route path="itc" element={<ItcCheck />} />
          <Route path="deadlines" element={<Deadlines />} />
          <Route path="ask-data" element={<AskData />} />
          <Route path="advisory" element={<Advisory />} />
          <Route path="notice-reply" element={<NoticeReply />} />
          <Route path="drafts" element={<Drafts />} />
          <Route path="approve" element={<ReviewApprove />} />
          <Route path="audit" element={<AuditLog />} />
          <Route path="*" element={<DeskNotFound />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
