import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Wifi, WifiOff, Pause, Play, X, RotateCcw, PauseCircle, PlayCircle, StopCircle } from 'lucide-react';
import DataTable, { type DataTableColumn } from '@/components/DataTable';
import StatusBadge from '@/components/StatusBadge';
import ProgressBar from '@/components/ProgressBar';
import EmptyState from '@/components/EmptyState';
import ProjectSelector from '@/components/ProjectSelector';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import { useWebSocket } from '@/hooks/useWebSocket';
import {
  cancelDownload,
  emitToast,
  listDownloads,
  pauseAllDownloads,
  pauseDownload,
  resumeAllDownloads,
  resumeDownload,
  retryDownload,
  startDownload,
  stopAllDownloads,
} from '@/services/apiClient';
import type { DownloadItem } from '@/types';
import { formatBytes, formatDuration, formatSpeed } from '@/utils/format';

type WsPayload = DownloadItem | { downloads: DownloadItem[] };

export default function DownloadManagerPage() {
  const { t } = useTranslation();
  const { projects, currentProject, setCurrentProject, loading: projectLoading } = useCurrentProject();
  const [downloads, setDownloads] = useState<Record<string, DownloadItem>>({});

  const wsPath = currentProject ? `/ws/downloads/${currentProject.id}` : null;
  const { status, lastEvent, reconnectAttempt } = useWebSocket<WsPayload>(wsPath, { enabled: !!currentProject });

  useEffect(() => {
    (async () => {
      if (!currentProject) {
        setDownloads({});
        return;
      }
      const data = await listDownloads({ project_id: currentProject.id });
      const list = Array.isArray(data) ? data : data?.items ?? [];
      const map: Record<string, DownloadItem> = {};
      list.forEach((d) => (map[d.id] = d));
      setDownloads(map);
    })();
  }, [currentProject]);

  useEffect(() => {
    if (!lastEvent) return;
    if ('downloads' in lastEvent) {
      const map: Record<string, DownloadItem> = {};
      lastEvent.downloads.forEach((d) => (map[d.id] = d));
      setDownloads(map);
    } else if ('id' in lastEvent) {
      setDownloads((prev) => ({ ...prev, [lastEvent.id]: { ...prev[lastEvent.id], ...lastEvent } }));
    }
  }, [lastEvent]);

  const list = useMemo(() => Object.values(downloads).sort((a, b) => (b.started_at ?? '').localeCompare(a.started_at ?? '')), [downloads]);

  async function handleAction(action: 'pause' | 'resume' | 'cancel' | 'retry' | 'start', item: DownloadItem) {
    const fn = { pause: pauseDownload, resume: resumeDownload, cancel: cancelDownload, retry: retryDownload, start: () => startDownload(item.reference_id) }[action];
    const result = await fn(item.id);
    if (result) setDownloads((prev) => ({ ...prev, [result.id]: result }));
  }

  async function handleBulk(action: 'pauseAll' | 'resumeAll' | 'stopAll') {
    if (!currentProject) return;
    const fn = { pauseAll: pauseAllDownloads, resumeAll: resumeAllDownloads, stopAll: stopAllDownloads }[action];
    const result = await fn(currentProject.id);
    if (result) emitToast({ type: 'info', message: 'common.confirm', detail: `${result.affected}` });
  }

  const columns: DataTableColumn<DownloadItem>[] = [
    {
      key: 'article',
      header: t('downloadManager.columns.article'),
      accessor: (d) => d.reference_title ?? '',
      render: (d) => <span className="line-clamp-2 max-w-xs font-medium text-navy-800 dark:text-navy-100">{d.reference_title ?? d.reference_id}</span>,
    },
    { key: 'provider', header: t('downloadManager.columns.provider'), accessor: (d) => d.provider_name ?? '—' },
    {
      key: 'progress',
      header: t('downloadManager.columns.progress'),
      render: (d) => <ProgressBar value={d.progress_pct ?? 0} showLabel className="w-32" variant={d.status === 'failed' ? 'red' : 'accent'} />,
    },
    { key: 'speed', header: t('downloadManager.columns.speed'), render: (d) => <span className="ltr-token">{formatSpeed(d.speed_bps)}</span> },
    {
      key: 'size',
      header: t('downloadManager.columns.size'),
      render: (d) => (
        <span className="ltr-token">
          {formatBytes(d.downloaded_bytes)} / {formatBytes(d.file_size)}
        </span>
      ),
    },
    {
      key: 'eta',
      header: t('downloadManager.columns.eta'),
      render: (d) => <span className="ltr-token">{formatDuration(d.eta_seconds)}</span>,
    },
    { key: 'retries', header: t('downloadManager.columns.retries'), accessor: (d) => d.retry_count ?? 0 },
    { key: 'status', header: t('downloadManager.columns.status'), render: (d) => <StatusBadge status={d.status} /> },
    {
      key: 'actions',
      header: t('downloadManager.columns.actions'),
      render: (d) => (
        <div className="flex items-center gap-1">
          {(d.status === 'queued' || d.status === 'failed' || d.status === 'cancelled') && (
            <IconButton icon={Play} label={t('downloadManager.controls.start')} onClick={() => handleAction('start', d)} />
          )}
          {d.status === 'in_progress' && <IconButton icon={Pause} label={t('downloadManager.controls.pause')} onClick={() => handleAction('pause', d)} />}
          {d.status === 'paused' && <IconButton icon={Play} label={t('downloadManager.controls.resume')} onClick={() => handleAction('resume', d)} />}
          {(d.status === 'failed' || d.status === 'cancelled') && (
            <IconButton icon={RotateCcw} label={t('downloadManager.controls.retry')} onClick={() => handleAction('retry', d)} />
          )}
          {d.status !== 'completed' && d.status !== 'cancelled' && (
            <IconButton icon={X} label={t('downloadManager.controls.cancel')} onClick={() => handleAction('cancel', d)} danger />
          )}
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('downloadManager.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('downloadManager.subtitle')}</p>
        </div>
        {!projectLoading && projects.length > 0 && (
          <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
        )}
      </div>

      {currentProject && (
        <>
          <ConnectionBanner status={status} reconnectAttempt={reconnectAttempt} />

          <div className="flex flex-wrap gap-2">
            <ActionBtn icon={PauseCircle} label={t('downloadManager.controls.pauseAll')} onClick={() => handleBulk('pauseAll')} />
            <ActionBtn icon={PlayCircle} label={t('downloadManager.controls.resumeAll')} onClick={() => handleBulk('resumeAll')} />
            <ActionBtn icon={StopCircle} label={t('downloadManager.controls.stopAll')} onClick={() => handleBulk('stopAll')} danger />
          </div>

          <div className="card">
            <DataTable
              columns={columns}
              rows={list}
              rowKey={(d) => d.id}
              emptyState={<EmptyState title={t('downloadManager.queueEmpty')} />}
            />
          </div>
        </>
      )}

      {!currentProject && !projectLoading && <EmptyState title={t('dashboard.noProjectSelected')} />}
    </div>
  );
}

function ConnectionBanner({ status, reconnectAttempt }: { status: string; reconnectAttempt: number }) {
  const { t } = useTranslation();
  if (status === 'open') {
    return (
      <div className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700 dark:bg-emerald-900/20 dark:text-emerald-300">
        <Wifi className="h-3.5 w-3.5" /> {t('status.working')}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-1 rounded-lg bg-amber-50 px-3 py-2 text-xs font-medium text-amber-700 dark:bg-amber-900/20 dark:text-amber-300">
      <span className="flex items-center gap-2">
        <WifiOff className="h-3.5 w-3.5" />
        {status === 'connecting' ? t('downloadManager.connecting') : t('downloadManager.reconnecting', { attempt: reconnectAttempt })}
      </span>
      <span className="text-[11px] opacity-80">{t('downloadManager.offlineHint')}</span>
    </div>
  );
}

function IconButton({ icon: Icon, label, onClick, danger = false }: { icon: typeof Play; label: string; onClick: () => void; danger?: boolean }) {
  return (
    <button
      type="button"
      title={label}
      onClick={(e) => {
        e.stopPropagation();
        onClick();
      }}
      className={`rounded-lg p-1.5 ${danger ? 'text-red-500 hover:bg-red-50 dark:hover:bg-red-900/30' : 'text-navy-500 hover:bg-navy-50 dark:hover:bg-navy-800'}`}
    >
      <Icon className="h-4 w-4" />
    </button>
  );
}

function ActionBtn({ icon: Icon, label, onClick, danger = false }: { icon: typeof PauseCircle; label: string; onClick: () => void; danger?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
        danger
          ? 'border-red-200 text-red-600 hover:bg-red-50 dark:border-red-900/40 dark:hover:bg-red-900/20'
          : 'border-navy-200 text-navy-600 hover:bg-navy-50 dark:border-navy-700 dark:text-navy-300 dark:hover:bg-navy-800'
      }`}
    >
      <Icon className="h-3.5 w-3.5" />
      {label}
    </button>
  );
}
