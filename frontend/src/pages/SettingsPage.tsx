import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ArrowUp, ArrowDown, Loader2 } from 'lucide-react';
import EmptyState from '@/components/EmptyState';
import { getSettings, listProviders, updateSettings } from '@/services/apiClient';
import type { FolderOrganizationMode, PreferredVersion, Provider, Settings } from '@/types';
import { previewFilenameTemplate } from '@/utils/filename';
import { useLanguage } from '@/contexts/LanguageContext';
import { useTheme } from '@/contexts/ThemeContext';

const FOLDER_MODES: FolderOrganizationMode[] = ['flat', 'by_year', 'by_topic', 'by_journal', 'by_author', 'by_session'];
const VERSION_OPTIONS: PreferredVersion[] = ['best_available', 'published', 'accepted_manuscript', 'preprint', 'ask'];
const LOG_LEVELS: Settings['log_level'][] = ['DEBUG', 'INFO', 'WARNING', 'ERROR'];
const REPORT_FORMATS: Settings['default_report_format'][] = ['xlsx', 'csv', 'pdf', 'html', 'json', 'txt'];
const CITATION_STYLES: Settings['default_citation_style'][] = ['apa', 'ieee', 'vancouver', 'chicago', 'harvard', 'mla'];

export default function SettingsPage() {
  const { t } = useTranslation();
  const { setLanguage } = useLanguage();
  const { setTheme } = useTheme();

  const [settings, setSettings] = useState<Settings | null>(null);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      const [settingsRes, providersRes] = await Promise.all([getSettings(), listProviders()]);
      setSettings(settingsRes);
      setProviders(providersRes ?? []);
      setLoading(false);
    })();
  }, []);

  function update<K extends keyof Settings>(key: K, value: Settings[K]) {
    setSettings((prev) => (prev ? { ...prev, [key]: value } : prev));
  }

  function moveProviderPriority(providerId: string, direction: -1 | 1) {
    if (!settings) return;
    const list = [...settings.provider_priority];
    const index = list.indexOf(providerId);
    if (index < 0) return;
    const target = index + direction;
    if (target < 0 || target >= list.length) return;
    [list[index], list[target]] = [list[target], list[index]];
    update('provider_priority', list);
  }

  function toggleEnabledProvider(providerId: string) {
    if (!settings) return;
    const set = new Set(settings.enabled_providers);
    if (set.has(providerId)) set.delete(providerId);
    else set.add(providerId);
    update('enabled_providers', Array.from(set));
  }

  async function handleSave() {
    if (!settings) return;
    setSaving(true);
    const result = await updateSettings(settings);
    setSaving(false);
    if (result) {
      setSettings(result);
      setLanguage(result.language);
      setTheme(result.theme);
    }
  }

  if (loading) return <p className="text-sm text-navy-400">{t('common.loading')}</p>;
  if (!settings) return <EmptyState title={t('common.noData')} />;

  const priorityProviders = settings.provider_priority
    .map((id) => providers.find((p) => p.id === id))
    .filter(Boolean) as Provider[];

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 pb-10">
      <div>
        <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('settings.title')}</h1>
        <p className="text-sm text-navy-400 dark:text-navy-400">{t('settings.subtitle')}</p>
      </div>

      <SectionCard title={t('settings.sections.general')}>
        <SelectField
          label={t('settings.fields.language')}
          value={settings.language}
          onChange={(v) => update('language', v as Settings['language'])}
          options={[{ value: 'fa', label: 'فارسی' }, { value: 'en', label: 'English' }]}
        />
        <SelectField
          label={t('settings.fields.theme')}
          value={settings.theme}
          onChange={(v) => update('theme', v as Settings['theme'])}
          options={[{ value: 'light', label: t('settings.fields.themeLight') }, { value: 'dark', label: t('settings.fields.themeDark') }]}
        />
      </SectionCard>

      <SectionCard title={t('settings.sections.downloads')}>
        <TextField label={t('settings.fields.downloadLocation')} value={settings.download_location} onChange={(v) => update('download_location', v)} ltr />
        <div>
          <TextField label={t('settings.fields.filenameTemplate')} value={settings.filename_template} onChange={(v) => update('filename_template', v)} ltr />
          <p className="mt-1 text-xs text-navy-400">
            {t('settings.fields.filenamePreview')}: <span className="ltr-token font-medium text-navy-600 dark:text-navy-200">{previewFilenameTemplate(settings.filename_template)}</span>
          </p>
        </div>
        <SelectField
          label={t('settings.fields.folderOrganization')}
          value={settings.folder_organization}
          onChange={(v) => update('folder_organization', v as FolderOrganizationMode)}
          options={FOLDER_MODES.map((m) => ({ value: m, label: t(`settings.folderModes.${m}`) }))}
        />
        <NumberField label={t('settings.fields.maxConcurrentDownloads')} value={settings.max_concurrent_downloads} onChange={(v) => update('max_concurrent_downloads', v)} />
        <NumberField label={t('settings.fields.requestTimeout')} value={settings.request_timeout_seconds} onChange={(v) => update('request_timeout_seconds', v)} />
        <NumberField label={t('settings.fields.retryCount')} value={settings.retry_count} onChange={(v) => update('retry_count', v)} />
        <NumberField label={t('settings.fields.maxFileSize')} value={settings.max_file_size_mb} onChange={(v) => update('max_file_size_mb', v)} />
        <SelectField
          label={t('settings.fields.preferredVersion')}
          value={settings.preferred_version}
          onChange={(v) => update('preferred_version', v as PreferredVersion)}
          options={VERSION_OPTIONS.map((v) => ({ value: v, label: t(`preferredVersion.${v}`) }))}
        />
      </SectionCard>

      <SectionCard title={t('settings.sections.providers')}>
        <div className="sm:col-span-2">
          <label className="mb-2 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('settings.fields.providerPriority')}</label>
          <ul className="flex flex-col gap-1.5">
            {priorityProviders.map((provider, index) => (
              <li key={provider.id} className="flex items-center justify-between rounded-lg border border-navy-100 px-3 py-2 text-sm dark:border-navy-800">
                <span>
                  <span className="ltr-token me-2 text-xs text-navy-400">{index + 1}.</span>
                  {provider.name}
                </span>
                <span className="flex items-center gap-1">
                  <button type="button" onClick={() => moveProviderPriority(provider.id, -1)} className="rounded-md p-1 hover:bg-navy-50 dark:hover:bg-navy-800" title={t('settings.moveUp')}>
                    <ArrowUp className="h-3.5 w-3.5" />
                  </button>
                  <button type="button" onClick={() => moveProviderPriority(provider.id, 1)} className="rounded-md p-1 hover:bg-navy-50 dark:hover:bg-navy-800" title={t('settings.moveDown')}>
                    <ArrowDown className="h-3.5 w-3.5" />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <div className="sm:col-span-2">
          <label className="mb-2 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('settings.fields.enabledProviders')}</label>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {providers.map((provider) => (
              <label key={provider.id} className="flex items-center gap-2 rounded-lg border border-navy-100 px-3 py-2 text-xs dark:border-navy-800">
                <input
                  type="checkbox"
                  checked={settings.enabled_providers.includes(provider.id)}
                  onChange={() => toggleEnabledProvider(provider.id)}
                  className="h-4 w-4 rounded border-navy-300 text-accent-600"
                />
                {provider.name}
              </label>
            ))}
          </div>
        </div>
      </SectionCard>

      <SectionCard title={t('settings.sections.advanced')}>
        <NumberField label={t('settings.fields.cacheDuration')} value={settings.cache_duration_minutes} onChange={(v) => update('cache_duration_minutes', v)} />
        <SelectField
          label={t('settings.fields.logLevel')}
          value={settings.log_level}
          onChange={(v) => update('log_level', v as Settings['log_level'])}
          options={LOG_LEVELS.map((l) => ({ value: l, label: l }))}
        />
        <SelectField
          label={t('settings.fields.defaultReportFormat')}
          value={settings.default_report_format}
          onChange={(v) => update('default_report_format', v as Settings['default_report_format'])}
          options={REPORT_FORMATS.map((f) => ({ value: f, label: t(`reports.exportFormats.${f}`) }))}
        />
        <SelectField
          label={t('settings.fields.defaultCitationStyle')}
          value={settings.default_citation_style}
          onChange={(v) => update('default_citation_style', v as Settings['default_citation_style'])}
          options={CITATION_STYLES.map((c) => ({ value: c, label: c.toUpperCase() }))}
        />
        <label className="flex items-center gap-2 text-sm text-navy-600 dark:text-navy-300">
          <input
            type="checkbox"
            checked={settings.auto_resume}
            onChange={(e) => update('auto_resume', e.target.checked)}
            className="h-4 w-4 rounded border-navy-300 text-accent-600"
          />
          {t('settings.fields.autoResume')}
        </label>
        <div className="sm:col-span-2">
          <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">
            {t('settings.fields.manualReviewThreshold')}: <span className="ltr-token font-semibold">{settings.manual_review_threshold}</span>
          </label>
          <input
            type="range"
            min={0}
            max={100}
            value={settings.manual_review_threshold}
            onChange={(e) => update('manual_review_threshold', Number(e.target.value))}
            className="w-full"
          />
        </div>
        <div className="sm:col-span-2">
          <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('settings.fields.customApiCredentials')}</label>
          <div className="flex flex-col gap-2">
            {providers.filter((p) => p.requires_api_key).map((provider) => (
              <div key={provider.id} className="flex items-center gap-2">
                <span className="w-32 shrink-0 truncate text-xs text-navy-500">{provider.name}</span>
                <input
                  type="password"
                  placeholder={t('settings.maskedPlaceholder')}
                  dir="ltr"
                  onChange={(e) =>
                    update('custom_api_credentials', { ...(settings.custom_api_credentials ?? {}), [provider.id]: e.target.value })
                  }
                  className="ltr-token flex-1 rounded-lg border border-navy-200 bg-white px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-900"
                />
              </div>
            ))}
          </div>
        </div>
      </SectionCard>

      <div className="flex justify-end">
        <button
          type="button"
          onClick={handleSave}
          disabled={saving}
          className="flex items-center gap-2 rounded-lg bg-accent-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-60"
        >
          {saving && <Loader2 className="h-4 w-4 animate-spin" />}
          {saving ? t('common.saving') : t('settings.save')}
        </button>
      </div>
    </div>
  );
}

function SectionCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="card grid grid-cols-1 gap-4 p-5 sm:grid-cols-2">
      <h3 className="sm:col-span-2 text-sm font-semibold text-navy-800 dark:text-navy-100">{title}</h3>
      {children}
    </section>
  );
}

function TextField({ label, value, onChange, ltr = false }: { label: string; value: string; onChange: (v: string) => void; ltr?: boolean }) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{label}</label>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        dir={ltr ? 'ltr' : undefined}
        className={`w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900 ${ltr ? 'ltr-token' : ''}`}
      />
    </div>
  );
}

function NumberField({ label, value, onChange }: { label: string; value: number; onChange: (v: number) => void }) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{label}</label>
      <input
        type="number"
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        dir="ltr"
        className="ltr-token w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
      />
    </div>
  );
}

function SelectField({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{label}</label>
      <select value={value} onChange={(e) => onChange(e.target.value)} className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900">
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}
