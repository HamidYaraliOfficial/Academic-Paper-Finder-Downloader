import type { LucideIcon } from 'lucide-react';
import clsx from 'clsx';

interface StatCardProps {
  label: string;
  value: string | number;
  icon?: LucideIcon;
  accent?: 'navy' | 'accent' | 'emerald' | 'amber' | 'red';
  hint?: string;
}

const ACCENT_CLASSES: Record<string, string> = {
  navy: 'bg-navy-50 text-navy-700 dark:bg-navy-800 dark:text-navy-200',
  accent: 'bg-accent-50 text-accent-700 dark:bg-accent-900/40 dark:text-accent-300',
  emerald: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300',
  amber: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  red: 'bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300',
};

export default function StatCard({ label, value, icon: Icon, accent = 'navy', hint }: StatCardProps) {
  return (
    <div className="card flex items-center gap-4 p-5">
      {Icon && (
        <div className={clsx('flex h-11 w-11 shrink-0 items-center justify-center rounded-xl2', ACCENT_CLASSES[accent])}>
          <Icon className="h-[1.375rem] w-[1.375rem]" />
        </div>
      )}
      <div className="min-w-0">
        <p className="truncate text-xs font-medium text-navy-400 dark:text-navy-300">{label}</p>
        <p className="ltr-token text-2xl font-semibold tracking-tight text-navy-900 dark:text-white">{value}</p>
        {hint && <p className="mt-0.5 truncate text-[11px] text-navy-400 dark:text-navy-400">{hint}</p>}
      </div>
    </div>
  );
}
