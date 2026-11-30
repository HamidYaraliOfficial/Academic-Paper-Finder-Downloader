import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { BookMarked, FolderOpen, FileText, Copy, Star, Search } from 'lucide-react';
import EmptyState from '@/components/EmptyState';
import { getLocalLibrary, emitToast, revealLocalLibraryItem, updateLocalLibraryItem } from '@/services/apiClient';
import type { LocalLibraryItem } from '@/types';
import { formatBytes } from '@/utils/format';

export default function LocalLibraryPage() {
  const { t } = useTranslation();
  const [items, setItems] = useState<LocalLibraryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [yearFilter, setYearFilter] = useState('');
  const [journalFilter, setJournalFilter] = useState('');
  const [favoritesOnly, setFavoritesOnly] = useState(false);

  async function load() {
    setLoading(true);
    const data = await getLocalLibrary();
    setItems(Array.isArray(data) ? data : data?.items ?? []);
    setLoading(false);
  }

  useEffect(() => {
    load();
  }, []);

  const years = useMemo(() => Array.from(new Set(items.map((i) => i.year).filter(Boolean))).sort(), [items]);
  const journals = useMemo(() => Array.from(new Set(items.map((i) => i.journal).filter(Boolean))), [items]);

  const filtered = useMemo(() => {
    return items.filter((item) => {
      if (favoritesOnly && !item.favorite) return false;
      if (yearFilter && String(item.year) !== yearFilter) return false;
      if (journalFilter && item.journal !== journalFilter) return false;
      if (!search.trim()) return true;
      const needle = search.trim().toLowerCase();
      return (
        item.title.toLowerCase().includes(needle) ||
        item.doi?.toLowerCase().includes(needle) ||
        item.authors?.some((a) => a.toLowerCase().includes(needle)) ||
        item.tags?.some((tag) => tag.toLowerCase().includes(needle))
      );
    });
  }, [items, search, yearFilter, journalFilter, favoritesOnly]);

  async function toggleFavorite(item: LocalLibraryItem) {
    const updated = await updateLocalLibraryItem(item.id, { favorite: !item.favorite });
    if (updated) setItems((prev) => prev.map((i) => (i.id === item.id ? updated : i)));
  }

  async function handleReveal(item: LocalLibraryItem) {
    await revealLocalLibraryItem(item.id);
  }

  async function copyText(text: string | null | undefined, label: string) {
    if (!text) return;
    await navigator.clipboard.writeText(text);
    emitToast({ type: 'success', message: label });
  }

  function citationFor(item: LocalLibraryItem): string {
    const authors = item.authors?.join(', ') ?? '';
    return `${authors} (${item.year ?? 'n.d.'}). ${item.title}. ${item.journal ?? ''}.`.trim();
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('localLibrary.title')}</h1>
        <p className="text-sm text-navy-400 dark:text-navy-400">{t('localLibrary.subtitle')}</p>
      </div>

      <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t('localLibrary.searchPlaceholder')}
            className="w-full rounded-lg border border-navy-200 bg-white py-2 ps-9 pe-3 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
          />
        </div>
        <select value={yearFilter} onChange={(e) => setYearFilter(e.target.value)} className="rounded-lg border border-navy-200 bg-white px-2 py-2 text-xs dark:border-navy-700 dark:bg-navy-900">
          <option value="">{t('localLibrary.filters.year')}</option>
          {years.map((y) => (
            <option key={String(y)} value={String(y)}>
              {y}
            </option>
          ))}
        </select>
        <select value={journalFilter} onChange={(e) => setJournalFilter(e.target.value)} className="rounded-lg border border-navy-200 bg-white px-2 py-2 text-xs dark:border-navy-700 dark:bg-navy-900">
          <option value="">{t('localLibrary.filters.journal')}</option>
          {journals.map((j) => (
            <option key={j} value={j ?? ''}>
              {j}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-1.5 text-xs text-navy-500 dark:text-navy-300">
          <input type="checkbox" checked={favoritesOnly} onChange={(e) => setFavoritesOnly(e.target.checked)} className="h-4 w-4 rounded border-navy-300 text-accent-600" />
          {t('localLibrary.filters.favoritesOnly')}
        </label>
      </div>

      {!loading && filtered.length === 0 && <EmptyState icon={BookMarked} title={t('localLibrary.empty')} />}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {filtered.map((item) => (
          <div key={item.id} className="card flex flex-col gap-2 p-4">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-start gap-2">
                <FileText className="mt-0.5 h-4 w-4 shrink-0 text-accent-600" />
                <p className="line-clamp-2 text-sm font-semibold text-navy-800 dark:text-navy-100">{item.title}</p>
              </div>
              <button type="button" onClick={() => toggleFavorite(item)} title={item.favorite ? t('localLibrary.unfavorite') : t('localLibrary.favorite')}>
                <Star className={`h-4 w-4 ${item.favorite ? 'fill-amber-400 text-amber-400' : 'text-navy-300'}`} />
              </button>
            </div>
            <p className="text-xs text-navy-400">
              {item.authors?.join(', ') || '—'} · <span className="ltr-token">{item.year ?? '—'}</span>
            </p>
            <p className="text-xs text-navy-400">{item.journal ?? '—'}</p>
            {item.doi && <p className="ltr-token text-xs text-navy-400">{item.doi}</p>}
            <p className="ltr-token text-[11px] text-navy-300">{formatBytes(item.file_size)}</p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {item.tags?.map((tag) => (
                <span key={tag} className="rounded-full bg-navy-50 px-2 py-0.5 text-[11px] text-navy-500 dark:bg-navy-800 dark:text-navy-300">
                  {tag}
                </span>
              ))}
            </div>
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              <ActionLink icon={FolderOpen} label={t('localLibrary.actions.open')} onClick={() => window.open(item.file_path, '_blank')} />
              <ActionLink icon={FolderOpen} label={t('localLibrary.actions.reveal')} onClick={() => handleReveal(item)} />
              <ActionLink icon={Copy} label={t('localLibrary.actions.copyDoi')} onClick={() => copyText(item.doi, 'common.copied')} />
              <ActionLink icon={Copy} label={t('localLibrary.actions.copyCitation')} onClick={() => copyText(citationFor(item), 'common.copied')} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function ActionLink({ icon: Icon, label, onClick }: { icon: typeof FolderOpen; label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="flex items-center gap-1 rounded-lg border border-navy-100 px-2 py-1 text-navy-500 hover:bg-navy-50 dark:border-navy-800 dark:text-navy-300 dark:hover:bg-navy-800">
      <Icon className="h-3.5 w-3.5" />
      {label}
    </button>
  );
}
