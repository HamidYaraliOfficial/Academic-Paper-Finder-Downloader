import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Search, PlayCircle, CheckCircle2, ExternalLink, Loader2 } from 'lucide-react';
import EmptyState from '@/components/EmptyState';
import StatusBadge from '@/components/StatusBadge';
import ProjectSelector from '@/components/ProjectSelector';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import {
  confirmSearchMatch,
  emitToast,
  getReferences,
  getSearchResults,
  triggerProjectSearch,
  triggerSearch,
} from '@/services/apiClient';
import type { Reference, SearchResult } from '@/types';
import { formatPercentage } from '@/utils/format';

export default function SearchEnginePage() {
  const { t } = useTranslation();
  const { projects, currentProject, setCurrentProject, loading: projectLoading } = useCurrentProject();

  const [references, setReferences] = useState<Reference[]>([]);
  const [selectedRef, setSelectedRef] = useState<Reference | null>(null);
  const [results, setResults] = useState<SearchResult[]>([]);
  const [resultsLoading, setResultsLoading] = useState(false);
  const [searchingRefId, setSearchingRefId] = useState<string | null>(null);
  const [searchingProject, setSearchingProject] = useState(false);

  useEffect(() => {
    (async () => {
      if (!currentProject) {
        setReferences([]);
        return;
      }
      const data = await getReferences(currentProject.id);
      setReferences(Array.isArray(data) ? data : data?.items ?? []);
    })();
  }, [currentProject]);

  async function loadResults(ref: Reference) {
    setSelectedRef(ref);
    setResultsLoading(true);
    const data = await getSearchResults(ref.id);
    setResults(data ?? []);
    setResultsLoading(false);
  }

  async function handleTriggerSearch(ref: Reference) {
    setSearchingRefId(ref.id);
    const job = await triggerSearch(ref.id);
    if (job) {
      emitToast({ type: 'info', message: 'searchEngine.jobStarted' });
      await loadResults(ref);
    }
    setSearchingRefId(null);
  }

  async function handleTriggerProjectSearch() {
    if (!currentProject) return;
    setSearchingProject(true);
    const job = await triggerProjectSearch(currentProject.id);
    if (job) emitToast({ type: 'info', message: 'searchEngine.jobStarted' });
    setSearchingProject(false);
  }

  async function handleConfirm(result: SearchResult) {
    if (!selectedRef) return;
    const updated = await confirmSearchMatch(selectedRef.id, result.id);
    if (updated) {
      emitToast({ type: 'success', message: 'common.confirm' });
      setReferences((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setSelectedRef(updated);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('searchEngine.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('searchEngine.subtitle')}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {!projectLoading && projects.length > 0 && (
            <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
          )}
          {currentProject && (
            <button
              type="button"
              onClick={handleTriggerProjectSearch}
              disabled={searchingProject}
              className="flex items-center gap-2 rounded-lg bg-accent-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-accent-700 disabled:opacity-60"
            >
              {searchingProject ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <PlayCircle className="h-3.5 w-3.5" />}
              {t('searchEngine.triggerProjectSearch')}
            </button>
          )}
        </div>
      </div>

      {!currentProject && !projectLoading && <EmptyState icon={Search} title={t('dashboard.noProjectSelected')} />}

      {currentProject && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
          <div className="card lg:col-span-2 flex max-h-[32rem] flex-col overflow-y-auto scrollbar-thin">
            <p className="sticky top-0 border-b border-navy-100 bg-white px-4 py-2 text-xs font-semibold text-navy-400 dark:border-navy-800 dark:bg-surface-dark-card">
              {t('searchEngine.selectReference')}
            </p>
            {references.length === 0 ? (
              <div className="p-4">
                <EmptyState title={t('referenceLibrary.noReferences')} />
              </div>
            ) : (
              <ul className="divide-y divide-navy-100 dark:divide-navy-800">
                {references.map((ref) => (
                  <li
                    key={ref.id}
                    onClick={() => loadResults(ref)}
                    className={`cursor-pointer px-4 py-3 text-sm transition-colors hover:bg-navy-50/70 dark:hover:bg-navy-800/50 ${
                      selectedRef?.id === ref.id ? 'bg-accent-50/70 dark:bg-accent-900/20' : ''
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="line-clamp-2 font-medium text-navy-800 dark:text-navy-100">{ref.title}</span>
                      <StatusBadge status={ref.status} />
                    </div>
                    <div className="mt-1 flex items-center justify-between text-xs text-navy-400">
                      <span>{ref.first_author ?? '—'} · <span className="ltr-token">{ref.year ?? '—'}</span></span>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleTriggerSearch(ref);
                        }}
                        disabled={searchingRefId === ref.id}
                        className="flex items-center gap-1 rounded-md bg-navy-100 px-2 py-1 text-[11px] font-medium text-navy-700 hover:bg-navy-200 dark:bg-navy-800 dark:text-navy-200"
                      >
                        {searchingRefId === ref.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Search className="h-3 w-3" />}
                        {t('searchEngine.triggerSearchFor')}
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="card lg:col-span-3 p-5">
            <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('searchEngine.providerResults')}</h3>
            {!selectedRef && <EmptyState title={t('searchEngine.noReferenceSelected')} />}
            {selectedRef && resultsLoading && <p className="text-xs text-navy-400">{t('searchEngine.searchingStatus')}</p>}
            {selectedRef && !resultsLoading && results.length === 0 && <EmptyState title={t('searchEngine.noResults')} />}
            {selectedRef && !resultsLoading && results.length > 0 && (
              <ul className="flex flex-col gap-2">
                {results.map((result) => (
                  <li key={result.id} className="rounded-xl border border-navy-100 p-3 text-sm dark:border-navy-800">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-medium text-navy-800 dark:text-navy-100">{result.provider_name ?? result.provider_id}</p>
                        <p className="line-clamp-1 text-xs text-navy-400">{result.title}</p>
                      </div>
                      <span className="ltr-token rounded-full bg-navy-50 px-2 py-0.5 text-xs font-semibold text-navy-600 dark:bg-navy-800 dark:text-navy-200">
                        {formatPercentage(result.confidence)}
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-navy-400">
                      {result.version && <span>{t(`preferredVersion.${result.version}`, { defaultValue: result.version })}</span>}
                      {result.license && <span>· {result.license}</span>}
                      {result.pdf_url && (
                        <a href={result.pdf_url} target="_blank" rel="noreferrer" className="ltr-token flex items-center gap-1 text-accent-600 hover:underline">
                          <ExternalLink className="h-3 w-3" /> PDF
                        </a>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleConfirm(result)}
                      className="mt-2 flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-100 dark:bg-emerald-900/30 dark:text-emerald-300"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {t('searchEngine.confirmMatch')}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
