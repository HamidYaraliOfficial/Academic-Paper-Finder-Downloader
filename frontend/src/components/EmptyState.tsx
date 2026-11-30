import type { LucideIcon } from 'lucide-react';
import { Inbox } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description?: string;
  icon?: LucideIcon;
  action?: React.ReactNode;
}

export default function EmptyState({ title, description, icon: Icon = Inbox, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl2 border border-dashed border-navy-200 bg-navy-50/40 px-6 py-14 text-center dark:border-navy-700 dark:bg-navy-900/40">
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-white text-navy-300 shadow-sm dark:bg-navy-800 dark:text-navy-500">
        <Icon className="h-6 w-6" />
      </div>
      <p className="text-sm font-semibold text-navy-700 dark:text-navy-200">{title}</p>
      {description && <p className="max-w-sm text-xs text-navy-400 dark:text-navy-400">{description}</p>}
      {action}
    </div>
  );
}
