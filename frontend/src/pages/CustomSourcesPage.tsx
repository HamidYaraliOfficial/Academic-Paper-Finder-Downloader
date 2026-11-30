import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Plug, Loader2, PlugZap } from 'lucide-react';
import DataTable, { type DataTableColumn } from '@/components/DataTable';
import StatusBadge from '@/components/StatusBadge';
import EmptyState from '@/components/EmptyState';
import { addCustomProvider, emitToast, listProviders, testProviderConnection, updateProvider } from '@/services/apiClient';
import type { CustomProviderInput, Provider } from '@/types';
import { formatDateTime, formatNumber } from '@/utils/format';
import { useLanguage } from '@/contexts/LanguageContext';

const EMPTY_FORM: CustomProviderInput = {
  name: '',
  base_url: '',
  search_endpoint: '',
  auth_type: 'none',
  auth_value: '',
  timeout_seconds: 30,
  rate_limit_per_minute: 30,
};

export default function CustomSourcesPage() {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const [providers, setProviders] = useState<Provider[]>([]);
  const [loading, setLoading] = useState(true);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [form, setForm] = useState<CustomProviderInput>(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    setLoading(true);
    const data = await listProviders();
    setProviders(data ?? []);
    setLoading(false);
  }

  useEffect(() => {
    load();
  }, []);

  async function toggleEnabled(provider: Provider) {
    const updated = await updateProvider(provider.id, { enabled: !provider.enabled });
    if (updated) setProviders((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
  }

  async function handleTest(provider: Provider) {
    setTestingId(provider.id);
    const result = await testProviderConnection(provider.id);
    if (result) emitToast({ type: result.status === 'ok' || result.status === 'working' ? 'success' : 'warning', message: 'customSources.testResultToast', detail: result.message });
    setTestingId(null);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.base_url.trim()) return;
    setSubmitting(true);
    const created = await addCustomProvider(form);
    setSubmitting(false);
    if (created) {
      emitToast({ type: 'success', message: 'customSources.addedToast' });
      setForm(EMPTY_FORM);
      load();
    }
  }

  const columns: DataTableColumn<Provider>[] = [
    { key: 'name', header: t('customSources.table.name'), accessor: (p) => p.name },
    { key: 'status', header: t('customSources.table.status'), render: (p) => <StatusBadge status={p.status} /> },
    {
      key: 'lastRequest',
      header: t('customSources.table.lastRequest'),
      render: (p) => <span className="ltr-token text-xs">{formatDateTime(p.last_checked, language)}</span>,
    },
    { key: 'discovered', header: t('customSources.table.discovered'), render: (p) => formatNumber(p.records_discovered ?? 0, language) },
    { key: 'downloads', header: t('customSources.table.downloads'), render: (p) => formatNumber(p.successful_downloads ?? 0, language) },
    {
      key: 'enabled',
      header: t('customSources.table.enabled'),
      render: (p) => (
        <button
          type="button"
          onClick={() => toggleEnabled(p)}
          className={`h-5 w-9 rounded-full transition-colors ${p.enabled ? 'bg-accent-600' : 'bg-navy-200 dark:bg-navy-700'}`}
        >
          <span className={`block h-4 w-4 translate-x-0.5 rounded-full bg-white shadow transition-transform ${p.enabled ? 'translate-x-4' : ''}`} />
        </button>
      ),
    },
    {
      key: 'actions',
      header: t('customSources.table.actions'),
      render: (p) => (
        <button
          type="button"
          onClick={() => handleTest(p)}
          disabled={testingId === p.id}
          className="flex items-center gap-1.5 rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs font-medium text-navy-600 hover:bg-navy-50 disabled:opacity-60 dark:border-navy-700 dark:text-navy-300 dark:hover:bg-navy-800"
        >
          {testingId === p.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <PlugZap className="h-3.5 w-3.5" />}
          {testingId === p.id ? t('customSources.testing') : t('customSources.testConnection')}
        </button>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('customSources.title')}</h1>
        <p className="text-sm text-navy-400 dark:text-navy-400">{t('customSources.subtitle')}</p>
      </div>

      <div className="card">
        <DataTable
          columns={columns}
          rows={providers}
          rowKey={(p) => p.id}
          isLoading={loading}
          emptyState={<EmptyState icon={Plug} title={t('customSources.noProviders')} />}
        />
      </div>

      <form onSubmit={handleSubmit} className="card flex flex-col gap-4 p-5">
        <h3 className="text-sm font-semibold text-navy-800 dark:text-navy-100">{t('customSources.addCustom')}</h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <TextField label={t('customSources.form.name')} value={form.name} onChange={(v) => setForm((f) => ({ ...f, name: v }))} />
          <TextField label={t('customSources.form.baseUrl')} value={form.base_url} onChange={(v) => setForm((f) => ({ ...f, base_url: v }))} ltr />
          <TextField label={t('customSources.form.searchEndpoint')} value={form.search_endpoint} onChange={(v) => setForm((f) => ({ ...f, search_endpoint: v }))} ltr />
          <div>
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('customSources.form.authType')}</label>
            <select
              value={form.auth_type}
              onChange={(e) => setForm((f) => ({ ...f, auth_type: e.target.value as CustomProviderInput['auth_type'] }))}
              className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm dark:border-navy-700 dark:bg-navy-900"
            >
              <option value="none">{t('customSources.form.none')}</option>
              <option value="api_key">{t('customSources.form.apiKey')}</option>
              <option value="bearer">{t('customSources.form.bearer')}</option>
              <option value="basic">{t('customSources.form.basic')}</option>
            </select>
          </div>
          {form.auth_type !== 'none' && (
            <TextField label={t('customSources.form.authValue')} value={form.auth_value ?? ''} onChange={(v) => setForm((f) => ({ ...f, auth_value: v }))} ltr masked />
          )}
          <NumberField label={t('customSources.form.timeout')} value={form.timeout_seconds} onChange={(v) => setForm((f) => ({ ...f, timeout_seconds: v }))} />
          <NumberField label={t('customSources.form.rateLimit')} value={form.rate_limit_per_minute ?? 0} onChange={(v) => setForm((f) => ({ ...f, rate_limit_per_minute: v }))} />
        </div>
        <div>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-700 disabled:opacity-60"
          >
            {t('customSources.form.submit')}
          </button>
        </div>
      </form>
    </div>
  );
}

function TextField({ label, value, onChange, ltr = false, masked = false }: { label: string; value: string; onChange: (v: string) => void; ltr?: boolean; masked?: boolean }) {
  return (
    <div>
      <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{label}</label>
      <input
        type={masked ? 'password' : 'text'}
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
