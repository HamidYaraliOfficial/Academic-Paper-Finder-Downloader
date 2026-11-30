import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
  LineChart,
  Line,
} from 'recharts';
import { FileStack, CheckCircle2, XCircle, HardDrive, Loader2, Database } from 'lucide-react';
import StatCard from '@/components/StatCard';
import EmptyState from '@/components/EmptyState';
import ProjectSelector from '@/components/ProjectSelector';
import StatusBadge from '@/components/StatusBadge';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import { getReportSummary, listDownloads, listProviders } from '@/services/apiClient';
import type { DownloadItem, Provider, ReportSummary } from '@/types';
import { formatBytes, formatNumber } from '@/utils/format';
import { useLanguage } from '@/contexts/LanguageContext';

const PIE_COLORS = ['#2563eb', '#f59e0b', '#ef4444', '#10b981', '#8b5cf6', '#06b6d4'];

export default function DashboardPage() {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const { projects, currentProject, setCurrentProject, loading: projectsLoading } = useCurrentProject();

  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [downloads, setDownloads] = useState<DownloadItem[]>([]);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [loadingData, setLoadingData] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!currentProject) {
        setSummary(null);
        setDownloads([]);
        return;
      }
      setLoadingData(true);
      const [summaryRes, downloadsRes, providersRes] = await Promise.all([
        getReportSummary(currentProject.id),
        listDownloads({ project_id: currentProject.id }),
        listProviders(),
      ]);
      if (!active) return;
      setSummary(summaryRes);
      setDownloads(Array.isArray(downloadsRes) ? downloadsRes : downloadsRes?.items ?? []);
      setProviders(providersRes ?? []);
      setLoadingData(false);
    }
    load();
    return () => {
      active = false;
    };
  }, [currentProject]);

  const currentJobs = useMemo(() => downloads.filter((d) => d.status === 'in_progress' || d.status === 'queued' || d.status === 'retrying'), [downloads]);

  const byYearData = useMemo(
    () => Object.entries(summary?.by_year ?? {}).map(([year, count]) => ({ year, count })),
    [summary],
  );
  const byRepositoryData = useMemo(
    () => Object.entries(summary?.by_repository ?? {}).map(([name, count]) => ({ name, count })),
    [summary],
  );
  const byFailureData = useMemo(
    () => Object.entries(summary?.by_failure_reason ?? {}).map(([reason, count]) => ({ reason, count })),
    [summary],
  );
  const byTopicData = useMemo(
    () => Object.entries(summary?.by_topic ?? {}).map(([name, value]) => ({ name, value })),
    [summary],
  );
  const dailyActivityData = summary?.daily_activity ?? [];

  const successRateData = summary
    ? [
        { name: t('reports.summary.successfullyDownloaded'), value: summary.successfully_downloaded },
        { name: t('reports.summary.downloadFailed'), value: summary.download_failed },
        { name: t('reports.summary.notFound'), value: summary.not_found },
        { name: t('reports.summary.paywalled'), value: summary.paywalled },
      ].filter((d) => d.value > 0)
    : [];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('dashboard.welcome')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('dashboard.welcomeSubtitle')}</p>
        </div>
        {!projectsLoading && (
          <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
        )}
      </div>

      {!currentProject && !projectsLoading && (
        <EmptyState
          icon={Database}
          title={t('dashboard.noProjectSelected')}
          description={t('dashboard.noRecentProjects')}
        />
      )}

      {currentProject && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <StatCard
              label={t('dashboard.statTotalReferences')}
              value={formatNumber(summary?.total_references ?? 0, language)}
              icon={FileStack}
              accent="navy"
            />
            <StatCard
              label={t('dashboard.statDownloaded')}
              value={formatNumber(summary?.successfully_downloaded ?? 0, language)}
              icon={CheckCircle2}
              accent="emerald"
            />
            <StatCard
              label={t('dashboard.statFailed')}
              value={formatNumber(summary?.download_failed ?? 0, language)}
              icon={XCircle}
              accent="red"
            />
            <StatCard
              label={t('dashboard.statLocalPdfs')}
              value={formatNumber((summary?.successfully_downloaded ?? 0) + (summary?.already_existed ?? 0), language)}
              icon={HardDrive}
              accent="accent"
            />
            <StatCard
              label={t('dashboard.statCurrentJobs')}
              value={formatNumber(currentJobs.length, language)}
              icon={Loader2}
              accent="amber"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard title={t('dashboard.charts.successRate')} empty={successRateData.length === 0} loading={loadingData}>
              <ResponsiveContainer width="100%" height={260}>
                <PieChart>
                  <Pie data={successRateData} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={2}>
                    {successRateData.map((_, index) => (
                      <Cell key={index} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title={t('dashboard.charts.byYear')} empty={byYearData.length === 0} loading={loadingData}>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={byYearData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="year" fontSize={12} />
                  <YAxis fontSize={12} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title={t('dashboard.charts.byRepository')} empty={byRepositoryData.length === 0} loading={loadingData}>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={byRepositoryData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" fontSize={12} allowDecimals={false} />
                  <YAxis type="category" dataKey="name" width={100} fontSize={12} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0b1e3d" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title={t('dashboard.charts.failedByReason')} empty={byFailureData.length === 0} loading={loadingData}>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={byFailureData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="reason" fontSize={11} interval={0} angle={-15} textAnchor="end" height={60} />
                  <YAxis fontSize={12} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#ef4444" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title={t('dashboard.charts.dailyActivity')} empty={dailyActivityData.length === 0} loading={loadingData}>
              <ResponsiveContainer width="100%" height={260}>
                <LineChart data={dailyActivityData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="date" fontSize={11} />
                  <YAxis fontSize={12} allowDecimals={false} />
                  <Tooltip />
                  <Line type="monotone" dataKey="count" stroke="#2563eb" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title={t('dashboard.charts.byTopic')} empty={byTopicData.length === 0} loading={loadingData}>
              <ResponsiveContainer width="100%" height={260}>
                <PieChart>
                  <Pie data={byTopicData} dataKey="value" nameKey="name" outerRadius={90}>
                    {byTopicData.map((_, index) => (
                      <Cell key={index} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </ChartCard>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="card p-5 lg:col-span-2">
              <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('dashboard.sourceAvailability')}</h3>
              {providers.length === 0 ? (
                <EmptyState title={t('common.noData')} />
              ) : (
                <ul className="flex flex-wrap gap-2">
                  {providers.map((provider) => (
                    <li key={provider.id} className="flex items-center gap-2 rounded-lg border border-navy-100 px-3 py-1.5 text-xs dark:border-navy-800">
                      <span className="font-medium text-navy-700 dark:text-navy-200">{provider.name}</span>
                      <StatusBadge status={provider.status} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="card p-5">
              <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('dashboard.storageUsage')}</h3>
              <p className="ltr-token text-2xl font-bold text-navy-900 dark:text-white">{formatBytes(summary?.total_downloaded_bytes)}</p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function ChartCard({ title, empty, loading, children }: { title: string; empty: boolean; loading: boolean; children: React.ReactNode }) {
  const { t } = useTranslation();
  return (
    <div className="card p-5">
      <h3 className="mb-2 text-sm font-semibold text-navy-800 dark:text-navy-100">{title}</h3>
      {loading ? (
        <div className="flex h-[260px] items-center justify-center text-xs text-navy-400">{t('common.loading')}</div>
      ) : empty ? (
        <div className="flex h-[260px] items-center justify-center">
          <EmptyState title={t('dashboard.charts.noData')} />
        </div>
      ) : (
        children
      )}
    </div>
  );
}
