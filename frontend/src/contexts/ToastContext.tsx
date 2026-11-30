import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCircle2, AlertTriangle, XCircle, Info, X } from 'lucide-react';
import { TOAST_EVENT, type ToastPayload } from '@/services/apiClient';

export interface ToastItem extends ToastPayload {
  id: string;
}

interface ToastContextValue {
  toasts: ToastItem[];
  pushToast: (toast: ToastPayload) => void;
  dismissToast: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((toast: ToastPayload) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setToasts((prev) => [...prev, { ...toast, id }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 6000);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  useEffect(() => {
    const handler = (event: Event) => {
      const custom = event as CustomEvent<ToastPayload>;
      pushToast(custom.detail);
    };
    window.addEventListener(TOAST_EVENT, handler);
    return () => window.removeEventListener(TOAST_EVENT, handler);
  }, [pushToast]);

  const value = useMemo(() => ({ toasts, pushToast, dismissToast }), [toasts, pushToast, dismissToast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastViewport />
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within a ToastProvider');
  return ctx;
}

const ICONS: Record<ToastPayload['type'], React.ReactNode> = {
  success: <CheckCircle2 className="h-5 w-5 text-emerald-500" />,
  error: <XCircle className="h-5 w-5 text-red-500" />,
  warning: <AlertTriangle className="h-5 w-5 text-amber-500" />,
  info: <Info className="h-5 w-5 text-accent-500" />,
};

function ToastViewport() {
  const { toasts, dismissToast } = useToast();
  const { t } = useTranslation();

  return (
    <div className="fixed bottom-4 start-4 z-[100] flex w-full max-w-sm flex-col gap-2">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className="animate-[fadeIn_0.15s_ease-out] flex items-start gap-3 rounded-xl border border-navy-100 bg-white p-3.5 shadow-card dark:border-navy-800 dark:bg-surface-dark-card"
          role="status"
        >
          {ICONS[toast.type]}
          <div className="flex-1 text-sm">
            <p className="font-medium text-navy-900 dark:text-navy-50">
              {typeof toast.message === 'string' ? t(toast.message, { defaultValue: toast.message }) : String(toast.message)}
            </p>
            {toast.detail && <p className="mt-0.5 text-xs text-navy-400 dark:text-navy-300">{toast.detail}</p>}
          </div>
          <button
            type="button"
            onClick={() => dismissToast(toast.id)}
            className="rounded-full p-1 text-navy-400 hover:bg-navy-50 hover:text-navy-700 dark:hover:bg-navy-800"
            aria-label={t('common.dismiss')}
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
}
