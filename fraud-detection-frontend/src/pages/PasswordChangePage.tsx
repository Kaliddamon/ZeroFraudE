import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { KeyRound, Lock, ShieldCheck } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { AppError, apiClient } from '@/services/api/apiClient';
import type { AuthResponse } from '@/types/api.types';

export function PasswordChangePage() {
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const token = localStorage.getItem('zfe_token');

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (newPassword !== confirmPassword) {
      setError('La confirmación no coincide con la nueva contraseña.');
      return;
    }
    if (newPassword.length < 12 || newPassword.length > 128) {
      setError('La nueva contraseña debe tener entre 12 y 128 caracteres.');
      return;
    }
    if (new TextEncoder().encode(newPassword).length > 72) {
      setError('La nueva contraseña no puede superar 72 bytes en UTF-8.');
      return;
    }
    if (newPassword === currentPassword) {
      setError('La nueva contraseña debe ser distinta de la actual.');
      return;
    }

    setLoading(true);
    try {
      const { data } = await apiClient.put<AuthResponse>('/auth/password', {
        currentPassword,
        newPassword,
      });
      localStorage.setItem('zfe_token', data.token);
      navigate('/dashboard', { replace: true });
    } catch (cause) {
      if (cause instanceof AppError && cause.code === 'INVALID_CREDENTIALS') {
        setError('La contraseña actual no es correcta. Verifícala e inténtalo de nuevo.');
      } else if (cause instanceof AppError) {
        setError(cause.message);
      } else {
        setError('No se pudo cambiar la contraseña. Inténtalo de nuevo.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full animate-[fade-in_0.5s_ease-out]">
      <div className="flex flex-col items-center mb-8">
        <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-[var(--brand-light)] to-[var(--brand)] flex items-center justify-center shadow-[var(--glow-brand)] mb-4">
          <ShieldCheck className="w-7 h-7 text-white" />
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-[var(--text-primary)]">
          ZeroFraud<span className="text-[var(--brand-light)]">E</span>
        </h1>
        <p className="text-sm text-[var(--text-muted)] mt-2 text-center">
          Para continuar, debes establecer una contraseña nueva.
        </p>
      </div>

      <Card className="shadow-2xl">
        <CardContent className="p-8">
          <form onSubmit={handleSubmit} className="flex flex-col gap-5">
            {error && (
              <div
                role="alert"
                aria-live="assertive"
                className="p-3 rounded-md bg-[rgba(239,68,68,0.1)] border border-[rgba(239,68,68,0.25)] text-[var(--risk-high)] text-sm font-medium text-center"
              >
                {error}
              </div>
            )}

            <Input
              label="Contraseña actual"
              name="currentPassword"
              type="password"
              autoComplete="current-password"
              leftIcon={<Lock className="w-4 h-4" />}
              labelPosition="top"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              required
            />
            <Input
              label="Nueva contraseña"
              name="newPassword"
              type="password"
              autoComplete="new-password"
              leftIcon={<KeyRound className="w-4 h-4" />}
              labelPosition="top"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              minLength={12}
              maxLength={128}
              hint="Mínimo 12 caracteres; máximo 72 bytes en UTF-8."
              required
            />
            <Input
              label="Confirmar nueva contraseña"
              name="confirmPassword"
              type="password"
              autoComplete="new-password"
              leftIcon={<KeyRound className="w-4 h-4" />}
              labelPosition="top"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              minLength={12}
              maxLength={128}
              required
            />

            <Button type="submit" className="w-full mt-2" size="lg" loading={loading}>
              Cambiar contraseña y continuar
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
