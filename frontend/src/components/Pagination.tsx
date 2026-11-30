import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useTranslation } from 'react-i18next';

interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}

export default function Pagination({ page, pageSize, total, onPageChange }: PaginationProps) {
  const { t } = useTranslation();
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  if (total === 0) return null;

  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);

  return (
    <div className="flex items-center justify-between gap-3 border-t border-navy-100 px-4 py-3 text-xs text-navy-500 dark:border-navy-800 dark:text-navy-300">
      <span>
        {t('pagination.range', { from, to, total })}
      </span>
      <div className="flex items-center gap-1">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-navy-100 disabled:opacity-40 dark:border-navy-800"
          aria-label={t('pagination.previous')}
        >
          <ChevronRight className="icon-flip h-4 w-4" />
        </button>
        <span className="min-w-[4.5rem] text-center">{t('pagination.pageOf', { page, totalPages })}</span>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-navy-100 disabled:opacity-40 dark:border-navy-800"
          aria-label={t('pagination.next')}
        >
          <ChevronLeft className="icon-flip h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
