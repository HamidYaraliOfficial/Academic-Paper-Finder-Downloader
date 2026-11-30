import clsx from 'clsx';

interface ProgressBarProps {
  value: number; // 0-100
  variant?: 'accent' | 'emerald' | 'amber' | 'red';
  showLabel?: boolean;
  className?: string;
}

const VARIANTS: Record<string, string> = {
  accent: 'bg-accent-600',
  emerald: 'bg-emerald-500',
  amber: 'bg-amber-500',
  red: 'bg-red-500',
};

export default function ProgressBar({ value, variant = 'accent', showLabel = false, className }: ProgressBarProps) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className={clsx('flex items-center gap-2', className)}>
      <div className="h-2 w-full overflow-hidden rounded-full bg-navy-100 dark:bg-navy-800">
        <div
          className={clsx('h-full rounded-full transition-all duration-300', VARIANTS[variant])}
          style={{ width: `${clamped}%` }}
          role="progressbar"
          aria-valuenow={clamped}
          aria-valuemin={0}
          aria-valuemax={100}
        />
      </div>
      {showLabel && <span className="ltr-token w-10 shrink-0 text-xs font-medium text-navy-500 dark:text-navy-300">{clamped.toFixed(0)}%</span>}
    </div>
  );
}
