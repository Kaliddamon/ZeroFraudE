import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import { AuthLayout } from '@/layouts/AuthLayout';
import { MainLayout } from '@/layouts/MainLayout';
import { LoginPage } from '@/pages/LoginPage';
import { PasswordChangePage } from '@/pages/PasswordChangePage';
import { DashboardPage } from '@/pages/DashboardPage';
import TransactionExplorer from '@/pages/TransactionExplorer';
import AlertCenter from '@/pages/AlertCenter';
import UserProfile from '@/pages/UserProfile';
import { ServerConnectingToast } from '@/components/ui/ServerConnectingToast';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

function PasswordChangeNavigation() {
  const navigate = useNavigate();

  useEffect(() => {
    const handleRequiredPasswordChange = () => {
      navigate('/change-password', { replace: true });
    };
    window.addEventListener('zfe:password-change-required', handleRequiredPasswordChange);
    return () => window.removeEventListener('zfe:password-change-required', handleRequiredPasswordChange);
  }, [navigate]);

  return null;
}

export function App() {
  useEffect(() => {
    // Warmup silencioso para despertar el backend si está en suspensión
    const apiUrl = import.meta.env.VITE_API_URL ?? '/api/v1';
    const healthUrl = apiUrl.replace(/\/api\/v1\/?$/, '') + '/actuator/health';
    fetch(healthUrl, { mode: 'no-cors' }).catch(() => {});
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ServerConnectingToast />
        <PasswordChangeNavigation />
        <Routes>
          {/* Public Routes */}
          <Route element={<AuthLayout />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/change-password" element={<PasswordChangePage />} />
          </Route>

          {/* Protected Routes */}
          <Route element={<MainLayout />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/transactions" element={<TransactionExplorer />} />
            <Route path="/alerts" element={<AlertCenter />} />
            <Route path="/behavior" element={<UserProfile />} />
            <Route path="/profile/:userId" element={<UserProfile />} />
            <Route path="/profile" element={<UserProfile />} />
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
