import clsx from 'clsx';
import { useTranslation } from 'react-i18next';
import type { DownloadStatus, ProviderConnectionStatus, ReferenceStatus } from '@/types';

type AnyStatus = ReferenceStatus | DownloadStatus | ProviderConnectionStatus | string;

const STYLES: Record<string, string> = {
  pending: 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300',
  extracted: 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300',
  needs_review: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  searching: 'bg-accent-50 text-accent-700 dark:bg-accent-900/30 dark:text-accent-300',
  found: 'bg-accent-50 text-accent-700 dark:bg-accent-900/30 dark:text-accent-300',
  downloading: 'bg-accent-50 text-accent-700 dark:bg-accent-900/30 dark:text-accent-300',
  in_progress: 'bg-accent-50 text-accent-700 dark:bg-accent-900/30 dark:text-accent-300',
  queued: 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300',
  retrying: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  paused: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  downloaded: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300',
  completed: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300',
  already_exists: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300',
  working: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300',
  paywalled: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  rate_limited: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  auth_required: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  not_found: 'bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300',
  failed: 'bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300',
  cancelled: 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300',
  unavailable: 'bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300',
  disabled: 'bg-navy-50 text-navy-400 dark:bg-navy-800 dark:text-navy-400',
  config_incomplete: 'bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  metadata_only: 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300',
  duplicate: 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300',
};

export default function StatusBadge({ status }: { status: AnyStatus }) {
  const { t } = useTranslation();
  const style = STYLES[status] ?? 'bg-navy-50 text-navy-500 dark:bg-navy-800 dark:text-navy-300';
  return (
    <span className={clsx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium', style)}>
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
      {t(`status.${status}`, { defaultValue: status })}
    </span>
  );
}
