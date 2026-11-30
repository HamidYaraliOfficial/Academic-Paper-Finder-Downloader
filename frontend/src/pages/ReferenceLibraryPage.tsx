import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X, RefreshCw, Download, FileDown, Trash2, GitMerge, Search, Library } from 'lucide-react';
import DataTable, { type DataTableColumn } from '@/components/DataTable';
import StatusBadge from '@/components/StatusBadge';
import EmptyState from '@/components/EmptyState';
import ConfirmDialog from '@/components/ConfirmDialog';
import ProjectSelector from '@/components/ProjectSelector';
import Pagination from '@/components/Pagination';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import {
  bulkReferenceAction,
  deleteReference,
  emitToast,
  exportReferences,
  getReferences,
  updateReference,
} from '@/services/apiClient';
import type { Reference, ReferenceStatus } from '@/types';
import { formatPercentage } from '@/utils/format';

const STATUS_FILTERS: (ReferenceStatus | 'all')[] = [
  'all',
  'pending',
  'extracted',
  'needs_review',
  'searching',
  'found',
  'downloading',
  'downloaded',
  'already_exists',
  'paywalled',
  'not_found',
  'metadata_only',
  'failed',
  'duplicate',
];

const PAGE_SIZE = 15;

export default function ReferenceLibraryPage() {
  const { t } = useTranslation();
  const { projects, currentProject, setCurrentProject, loading: projectLoading } = useCurrentProject();

  const [references, setReferences] = useState<Reference[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<ReferenceStatus | 'all'>('all');
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [page, setPage] = useState(1);
  const [activeReference, setActiveReference] = useState<Reference | null>(null);
  const [editDraft, setEditDraft] = useState<Partial<Reference>>({});
  const [confirmDelete, setConfirmDelete] = useState<{ mode: 'single' | 'bulk'; id?: string } | null>(null);

  async function loadReferences() {
    if (!currentProject) {
      setReferences([]);
      return;
    }
    setLoading(true);
    const data = await getReferences(currentProject.id);
    const list = Array.isArray(data) ? data : data?.items ?? [];
    setReferences(list);
    setLoading(false);
  }

  useEffect(() => {
    loadReferences();
    setSelected(new Set());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentProject]);

  const filtered = useMemo(() => {
    return references.filter((ref) => {
      if (statusFilter !== 'all' && ref.status !== statusFilter) return false;
      if (!search.trim()) return true;
      const needle = search.trim().toLowerCase();
      return (
        ref.title?.toLowerCase().includes(needle) ||
        ref.first_author?.toLowerCase().includes(needle) ||
        ref.doi?.toLowerCase().includes(needle)
      );
    });
  }, [references, search, statusFilter]);

  const paged = useMemo(() => filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE), [filtered, page]);

  async function runBulk(action: 'retry' | 'download' | 'delete' | 'export' | 'merge') {
    if (!currentProject) return;
    if (selected.size === 0) {
      emitToast({ type: 'warning', message: 'referenceLibrary.noSelection' });
      return;
    }
    if (action === 'delete') {
      setConfirmDelete({ mode: 'bulk' });
      return;
    }
    if (action === 'export') {
      await exportReferences(currentProject.id, 'xlsx', Array.from(selected));
      return;
    }
    const result = await bulkReferenceAction(currentProject.id, action, Array.from(selected));
    if (result) {
      emitToast({ type: 'success', message: 'common.confirm', detail: `${result.affected}` });
      loadReferences();
    }
  }

  async function confirmDeletion() {
    if (!currentProject || !confirmDelete) return;
    if (confirmDelete.mode === 'single' && confirmDelete.id) {
      const ok = await deleteReference(confirmDelete.id);
      if (ok !== null) {
        setReferences((prev) => prev.filter((r) => r.id !== confirmDelete.id));
        setActiveReference(null);
      }
    } else {
      const result = await bulkReferenceAction(currentProject.id, 'delete', Array.from(selected));
      if (result) {
        setReferences((prev) => prev.filter((r) => !selected.has(r.id)));
        setSelected(new Set());
      }
    }
    setConfirmDelete(null);
  }

  function openDetails(ref: Reference) {
    setActiveReference(ref);
    setEditDraft(ref);
  }

  async function saveEdits() {
    if (!activeReference) return;
    const updated = await updateReference(activeReference.id, editDraft);
    if (updated) {
      setReferences((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setActiveReference(updated);
      emitToast({ type: 'success', message: 'common.confirm' });
    }
  }

  const columns: DataTableColumn<Reference>[] = [
    {
      key: 'title',
      header: t('referenceLibrary.columns.title'),
      sortable: true,
      accessor: (r) => r.title,
      render: (r) => <span className="line-clamp-2 max-w-xs font-medium text-navy-800 dark:text-navy-100">{r.title}</span>,
    },
    {
      key: 'first_author',
      header: t('referenceLibrary.columns.firstAuthor'),
      sortable: true,
      accessor: (r) => r.first_author ?? '',
    },
    {
      key: 'year',
      header: t('referenceLibrary.columns.year'),
      sortable: true,
      accessor: (r) => r.year ?? 0,
      render: (r) => <span className="ltr-token">{r.year ?? '—'}</span>,
    },
    { key: 'journal', header: t('referenceLibrary.columns.journal'), accessor: (r) => r.journal ?? '—' },
    {
      key: 'doi',
      header: t('referenceLibrary.columns.doi'),
      accessor: (r) => r.doi ?? '',
      render: (r) => <span className="ltr-token text-xs text-navy-500">{r.doi ?? '—'}</span>,
    },
    {
      key: 'confidence',
      header: t('referenceLibrary.columns.confidence'),
      sortable: true,
      accessor: (r) => r.matching_confidence ?? -1,
      render: (r) => <span className="ltr-token">{formatPercentage(r.matching_confidence)}</span>,
    },
    {
      key: 'sources',
      header: t('referenceLibrary.columns.sourcesChecked'),
      accessor: (r) => r.sources_checked ?? 0,
    },
    {
      key: 'available',
      header: t('referenceLibrary.columns.available'),
      render: (r) => (r.download_available ? t('referenceLibrary.yesAvailable') : t('referenceLibrary.noAvailable')),
    },
    { key: 'status', header: t('referenceLibrary.columns.status'), render: (r) => <StatusBadge status={r.status} /> },
    {
      key: 'actions',
      header: t('referenceLibrary.columns.actions'),
      render: (r) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            setConfirmDelete({ mode: 'single', id: r.id });
          }}
          className="rounded-lg p-1.5 text-navy-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-900/30"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('referenceLibrary.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('referenceLibrary.subtitle')}</p>
        </div>
        {!projectLoading && projects.length > 0 && (
          <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
        )}
      </div>

      {!currentProject && !projectLoading && <EmptyState icon={Library} title={t('dashboard.noProjectSelected')} />}

      {currentProject && (
        <div className="card flex flex-col">
          <div className="flex flex-col gap-3 border-b border-navy-100 p-4 sm:flex-row sm:items-center sm:justify-between dark:border-navy-800">
            <div className="flex flex-1 items-center gap-2">
              <div className="relative flex-1 max-w-sm">
                <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
                <input
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder={t('referenceLibrary.searchPlaceholder')}
                  className="w-full rounded-lg border border-navy-200 bg-white py-2 ps-9 pe-3 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
                />
              </div>
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value as ReferenceStatus | 'all');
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
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-navy-400">{t('referenceLibrary.selectedCount', { count: selected.size })}</span>
              <ActionButton icon={RefreshCw} label={t('referenceLibrary.bulkRetry')} onClick={() => runBulk('retry')} />
              <ActionButton icon={Download} label={t('referenceLibrary.bulkDownload')} onClick={() => runBulk('download')} />
              <ActionButton icon={FileDown} label={t('referenceLibrary.bulkExport')} onClick={() => runBulk('export')} />
              <ActionButton icon={GitMerge} label={t('referenceLibrary.bulkMerge')} onClick={() => runBulk('merge')} />
              <ActionButton icon={Trash2} label={t('referenceLibrary.bulkDelete')} onClick={() => runBulk('delete')} danger />
            </div>
          </div>

          <DataTable
            columns={columns}
            rows={paged}
            rowKey={(r) => r.id}
            selectable
            selectedKeys={selected}
            allKeysAcrossPages={filtered.map((r) => r.id)}
            onSelectionChange={setSelected}
            onRowClick={openDetails}
            isLoading={loading}
            emptyState={<EmptyState title={t('referenceLibrary.noReferences')} />}
          />
          <Pagination page={page} pageSize={PAGE_SIZE} total={filtered.length} onPageChange={setPage} />
        </div>
      )}

      {activeReference && (
        <div className="fixed inset-0 z-[80] flex justify-end bg-navy-950/40">
          <div className="h-full w-full max-w-md overflow-y-auto bg-white p-5 shadow-xl dark:bg-surface-dark-card">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-navy-900 dark:text-white">{t('referenceLibrary.detailsPanelTitle')}</h3>
              <button type="button" onClick={() => setActiveReference(null)} className="rounded-full p-1.5 text-navy-400 hover:bg-navy-50 dark:hover:bg-navy-800">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex flex-col gap-3 text-sm">
              <Field label={t('referenceLibrary.columns.title')}>
                <input
                  value={editDraft.title ?? ''}
                  onChange={(e) => setEditDraft((d) => ({ ...d, title: e.target.value }))}
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
                />
              </Field>
              <Field label={t('referenceLibrary.columns.firstAuthor')}>
                <input
                  value={editDraft.first_author ?? ''}
                  onChange={(e) => setEditDraft((d) => ({ ...d, first_author: e.target.value }))}
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
                />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label={t('referenceLibrary.columns.year')}>
                  <input
                    type="number"
                    value={editDraft.year ?? ''}
                    onChange={(e) => setEditDraft((d) => ({ ...d, year: Number(e.target.value) }))}
                    dir="ltr"
                    className="ltr-token w-full rounded-lg border border-navy-200 px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
                  />
                </Field>
                <Field label={t('referenceLibrary.columns.journal')}>
                  <input
                    value={editDraft.journal ?? ''}
                    onChange={(e) => setEditDraft((d) => ({ ...d, journal: e.target.value }))}
                    className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
                  />
                </Field>
              </div>
              <Field label={t('referenceLibrary.columns.doi')}>
                <input
                  value={editDraft.doi ?? ''}
                  onChange={(e) => setEditDraft((d) => ({ ...d, doi: e.target.value }))}
                  dir="ltr"
                  className="ltr-token w-full rounded-lg border border-navy-200 px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
                />
              </Field>
              <Field label={t('referenceLibrary.originalReference')}>
                <p className="rounded-lg border border-navy-100 bg-navy-50/50 p-3 text-xs text-navy-500 dark:border-navy-800 dark:bg-navy-900/40">
                  {activeReference.original_reference ?? '—'}
                </p>
              </Field>

              <button
                type="button"
                onClick={saveEdits}
                className="mt-2 rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-700"
              >
                {t('referenceLibrary.saveChanges')}
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={!!confirmDelete}
        danger
        title={t('referenceLibrary.confirmDeleteTitle')}
        description={confirmDelete?.mode === 'bulk' ? t('referenceLibrary.confirmBulkDeleteDesc') : t('referenceLibrary.confirmDeleteDesc')}
        onConfirm={confirmDeletion}
        onCancel={() => setConfirmDelete(null)}
      />
    </div>
  );
}

function ActionButton({
  icon: Icon,
  label,
  onClick,
  danger = false,
}: {
  icon: typeof RefreshCw;
  label: string;
  onClick: () => void;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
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

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs font-medium text-navy-500 dark:text-navy-300">{label}</span>
      {children}
    </label>
  );
}
