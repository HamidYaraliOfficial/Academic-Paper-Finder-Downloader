import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { BarChart3, FileDown } from 'lucide-react';
import DataTable, { type DataTableColumn } from '@/components/DataTable';
import StatusBadge from '@/components/StatusBadge';
import EmptyState from '@/components/EmptyState';
import StatCard from '@/components/StatCard';
import ProjectSelector from '@/components/ProjectSelector';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import { downloadReportFile, getProviderStatistics, getReportDetails, getReportSummary } from '@/services/apiClient';
import type { Reference, ReportSummary } from '@/types';
import { formatBytes, formatDuration, formatNumber, formatPercentage } from '@/utils/format';
import { useLanguage } from '@/contexts/LanguageContext';

const EXPORT_FORMATS: Array<'xlsx' | 'csv' | 'pdf' | 'html' | 'json' | 'txt'> = ['xlsx', 'csv', 'pdf', 'html', 'json', 'txt'];

export default function ReportsAnalyticsPage() {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const { projects, currentProject, setCurrentProject, loading: projectLoading } = useCurrentProject();

  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [providerStats, setProviderStats] = useState<{ provider_name: string; discovered: number; downloaded: number }[]>([]);
  const [details, setDetails] = useState<Reference[]>([]);
  const [loading, setLoading] = useState(false);
  const [exportingFormat, setExportingFormat] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      if (!currentProject) {
        setSummary(null);
        setProviderStats([]);
        setDetails([]);
        return;
      }
      setLoading(true);
      const [summaryRes, statsRes, detailsRes] = await Promise.all([
        getReportSummary(currentProject.id),
        getProviderStatistics(currentProject.id),
        getReportDetails(currentProject.id),
      ]);
      setSummary(summaryRes);
      setProviderStats(statsRes ?? []);
      setDetails(Array.isArray(detailsRes) ? detailsRes : detailsRes?.items ?? []);
      setLoading(false);
    })();
  }, [currentProject]);

  const summaryCards = useMemo(() => {
    if (!summary) return [];
    return [
      { key: 'totalReferences', value: summary.total_references },
      { key: 'successfullyDownloaded', value: summary.successfully_downloaded },
      { key: 'alreadyExisted', value: summary.already_existed },
      { key: 'paywalled', value: summary.paywalled },
      { key: 'notFound', value: summary.not_found },
      { key: 'needsReview', value: summary.requires_review },
      { key: 'downloadFailed', value: summary.download_failed },
      { key: 'duplicates', value: summary.duplicates },
    ];
  }, [summary]);

  async function handleExport(format: 'xlsx' | 'csv' | 'pdf' | 'html' | 'json' | 'txt') {
    if (!currentProject) return;
    setExportingFormat(format);
    await downloadReportFile(currentProject.id, format);
    setExportingFormat(null);
  }

  const detailColumns: DataTableColumn<Reference>[] = [
    { key: 'title', header: t('referenceLibrary.columns.title'), accessor: (r) => r.title, render: (r) => <span className="line-clamp-2 max-w-xs">{r.title}</span> },
    { key: 'doi', header: t('referenceLibrary.columns.doi'), render: (r) => <span className="ltr-token text-xs">{r.doi ?? '—'}</span> },
    { key: 'status', header: t('referenceLibrary.columns.status'), render: (r) => <StatusBadge status={r.status} /> },
    { key: 'confidence', header: t('referenceLibrary.columns.confidence'), render: (r) => <span className="ltr-token">{formatPercentage(r.matching_confidence)}</span> },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('reports.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('reports.subtitle')}</p>
        </div>
        {!projectLoading && projects.length > 0 && (
          <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
        )}
      </div>

      {!currentProject && !projectLoading && <EmptyState icon={BarChart3} title={t('dashboard.noProjectSelected')} />}

      {currentProject && !loading && !summary && <EmptyState icon={BarChart3} title={t('reports.noReportYet')} />}

      {currentProject && summary && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {summaryCards.map((card) => (
              <StatCard key={card.key} label={t(`reports.summary.${card.key}`)} value={formatNumber(card.value, language)} />
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <StatCard label={t('reports.summary.retrievalPercentage')} value={formatPercentage(summary.overall_retrieval_percentage)} accent="accent" />
            <StatCard label={t('reports.summary.processingTime')} value={formatDuration(summary.total_processing_time_seconds)} accent="navy" />
            <StatCard label={t('reports.summary.totalSize')} value={formatBytes(summary.total_downloaded_size_bytes ?? summary.total_downloaded_bytes)} accent="emerald" />
          </div>

          <div className="card p-5">
            <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('reports.providerStatistics')}</h3>
            {providerStats.length === 0 ? (
              <EmptyState title={t('common.noData')} />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-navy-100 text-xs text-navy-400 dark:border-navy-800">
                    <th className="px-2 py-2 text-start">{t('customSources.table.name')}</th>
                    <th className="px-2 py-2 text-start">{t('customSources.table.discovered')}</th>
                    <th className="px-2 py-2 text-start">{t('customSources.table.downloads')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-100 dark:divide-navy-800">
                  {providerStats.map((row) => (
                    <tr key={row.provider_name}>
                      <td className="px-2 py-2">{row.provider_name}</td>
                      <td className="px-2 py-2 ltr-token">{formatNumber(row.discovered, language)}</td>
                      <td className="px-2 py-2 ltr-token">{formatNumber(row.downloaded, language)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="card">
            <div className="flex items-center justify-between border-b border-navy-100 p-4 dark:border-navy-800">
              <h3 className="text-sm font-semibold text-navy-800 dark:text-navy-100">{t('reports.detailedResults')}</h3>
              <div className="flex flex-wrap items-center gap-2">
                {EXPORT_FORMATS.map((format) => (
                  <button
                    key={format}
                    type="button"
                    onClick={() => handleExport(format)}
                    disabled={exportingFormat === format}
                    className="flex items-center gap-1.5 rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs font-medium text-navy-600 hover:bg-navy-50 disabled:opacity-50 dark:border-navy-700 dark:text-navy-300 dark:hover:bg-navy-800"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    {t(`reports.exportFormats.${format}`)}
                  </button>
                ))}
              </div>
            </div>
            <DataTable
              columns={detailColumns}
              rows={details}
              rowKey={(r) => r.id}
              isLoading={loading}
              emptyState={<EmptyState title={t('common.noData')} />}
            />
          </div>
        </>
      )}
    </div>
  );
}
