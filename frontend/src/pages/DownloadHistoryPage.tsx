import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { History } from 'lucide-react';
import DataTable, { type DataTableColumn } from '@/components/DataTable';
import StatusBadge from '@/components/StatusBadge';
import EmptyState from '@/components/EmptyState';
import Pagination from '@/components/Pagination';
import ProjectSelector from '@/components/ProjectSelector';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import { listDownloads } from '@/services/apiClient';
import type { DownloadItem, DownloadStatus } from '@/types';
import { formatBytes, formatDateTime } from '@/utils/format';
import { useLanguage } from '@/contexts/LanguageContext';

const STATUS_FILTERS: (DownloadStatus | 'all')[] = ['all', 'completed', 'failed', 'cancelled', 'paused', 'queued', 'in_progress', 'retrying'];
const PAGE_SIZE = 15;

export default function DownloadHistoryPage() {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const { projects, currentProject, setCurrentProject, loading: projectLoading } = useCurrentProject();
  const [downloads, setDownloads] = useState<DownloadItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<DownloadStatus | 'all'>('all');
  const [page, setPage] = useState(1);

  useEffect(() => {
    (async () => {
      if (!currentProject) {
        setDownloads([]);
        return;
      }
      setLoading(true);
      const data = await listDownloads({ project_id: currentProject.id });
      setDownloads(Array.isArray(data) ? data : data?.items ?? []);
      setLoading(false);
    })();
  }, [currentProject]);

  const filtered = useMemo(
    () => downloads.filter((d) => statusFilter === 'all' || d.status === statusFilter),
    [downloads, statusFilter],
  );
  const paged = useMemo(() => filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE), [filtered, page]);

  const columns: DataTableColumn<DownloadItem>[] = [
    { key: 'article', header: t('downloadHistory.columns.article'), accessor: (d) => d.reference_title ?? d.reference_id },
    { key: 'provider', header: t('downloadHistory.columns.provider'), accessor: (d) => d.provider_name ?? '—' },
    {
      key: 'filePath',
      header: t('downloadHistory.columns.filePath'),
      render: (d) => <span className="ltr-token line-clamp-1 max-w-xs text-xs text-navy-500">{d.file_path ?? '—'}</span>,
    },
    { key: 'size', header: t('downloadHistory.columns.size'), render: (d) => <span className="ltr-token">{formatBytes(d.file_size)}</span> },
    { key: 'status', header: t('downloadHistory.columns.status'), render: (d) => <StatusBadge status={d.status} /> },
    {
      key: 'startedAt',
      header: t('downloadHistory.columns.startedAt'),
      render: (d) => <span className="ltr-token text-xs">{formatDateTime(d.started_at, language)}</span>,
    },
    {
      key: 'completedAt',
      header: t('downloadHistory.columns.completedAt'),
      render: (d) => <span className="ltr-token text-xs">{formatDateTime(d.completed_at, language)}</span>,
    },
    {
      key: 'error',
      header: t('downloadHistory.columns.error'),
      render: (d) => <span className="line-clamp-1 max-w-xs text-xs text-red-500">{d.error_message ?? '—'}</span>,
    },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('downloadHistory.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('downloadHistory.subtitle')}</p>
        </div>
        <div className="flex items-center gap-2">
          {!projectLoading && projects.length > 0 && (
            <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
          )}
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value as DownloadStatus | 'all');
              setPage(1);
            }}
            className="rounded-lg border border-navy-200 bg-white px-2 py-2 text-xs dark:border-navy-700 dark:bg-navy-900"
          >
            {STATUS_FILTERS.map((s) => (
              <option key={s} value={s}>
                {s === 'all' ? t('common.all') : t(`status.${s}`)}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!currentProject && !projectLoading && <EmptyState icon={History} title={t('dashboard.noProjectSelected')} />}

      {currentProject && (
        <div className="card">
          <DataTable
            columns={columns}
            rows={paged}
            rowKey={(d) => d.id}
            isLoading={loading}
            emptyState={<EmptyState title={t('downloadHistory.noDownloads')} />}
          />
          <Pagination page={page} pageSize={PAGE_SIZE} total={filtered.length} onPageChange={setPage} />
        </div>
      )}
    </div>
  );
}
