import { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';
import { useTranslation } from 'react-i18next';

export interface DataTableColumn<T> {
  key: string;
  header: string;
  render?: (row: T) => React.ReactNode;
  accessor?: (row: T) => string | number | null | undefined;
  sortable?: boolean;
  className?: string;
  headerClassName?: string;
}

interface DataTableProps<T> {
  columns: DataTableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  selectable?: boolean;
  selectedKeys?: Set<string>;
  onSelectionChange?: (keys: Set<string>) => void;
  /** Full set of row keys across ALL pages (not just the current page's
   * `rows`), used to power a "select all N matching items" action in the
   * header checkbox when the table is paginated externally. */
  allKeysAcrossPages?: string[];
  onRowClick?: (row: T) => void;
  isLoading?: boolean;
  emptyState?: React.ReactNode;
}

type SortDirection = 'asc' | 'desc' | null;

export default function DataTable<T>({
  columns,
  rows,
  rowKey,
  selectable = false,
  selectedKeys,
  onSelectionChange,
  allKeysAcrossPages,
  onRowClick,
  isLoading = false,
  emptyState,
}: DataTableProps<T>) {
  const { t } = useTranslation();
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<SortDirection>(null);

  const sortedRows = useMemo(() => {
    if (!sortKey) return rows;
    const column = columns.find((c) => c.key === sortKey);
    if (!column?.accessor) return rows;
    const copy = [...rows];
    copy.sort((a, b) => {
      const av = column.accessor!(a);
      const bv = column.accessor!(b);
      if (av === bv) return 0;
      if (av === undefined || av === null) return 1;
      if (bv === undefined || bv === null) return -1;
      const result = av > bv ? 1 : -1;
      return sortDir === 'desc' ? -result : result;
    });
    return copy;
  }, [rows, sortKey, sortDir, columns]);

  const toggleSort = (column: DataTableColumn<T>) => {
    if (!column.sortable) return;
    if (sortKey !== column.key) {
      setSortKey(column.key);
      setSortDir('asc');
    } else if (sortDir === 'asc') {
      setSortDir('desc');
    } else {
      setSortKey(null);
      setSortDir(null);
    }
  };

  const allSelected = selectable && rows.length > 0 && rows.every((r) => selectedKeys?.has(rowKey(r)));
  const allAcrossPagesSelected =
    selectable && !!allKeysAcrossPages && allKeysAcrossPages.length > 0 && allKeysAcrossPages.every((k) => selectedKeys?.has(k));
  const toggleSelectAll = () => {
    if (!onSelectionChange) return;
    if (allSelected) onSelectionChange(new Set());
    else onSelectionChange(new Set(rows.map(rowKey)));
  };
  const selectAllAcrossPages = () => onSelectionChange?.(new Set(allKeysAcrossPages ?? []));
  const toggleSelectRow = (key: string) => {
    if (!onSelectionChange || !selectedKeys) return;
    const next = new Set(selectedKeys);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    onSelectionChange(next);
  };

  return (
    <>
    {selectable && allKeysAcrossPages && allKeysAcrossPages.length > rows.length && (
      <div className="flex items-center gap-2 border-b border-navy-100 bg-navy-50/50 px-3 py-2 text-xs text-navy-600 dark:border-navy-800 dark:bg-navy-900/30 dark:text-navy-300">
        {allAcrossPagesSelected ? (
          <span>{t('common.allMatchingSelected', { count: allKeysAcrossPages.length })}</span>
        ) : (
          <button type="button" onClick={selectAllAcrossPages} className="font-medium text-accent-600 hover:underline">
            {t('common.selectAllMatching', { count: allKeysAcrossPages.length })}
          </button>
        )}
        {allAcrossPagesSelected && (
          <button type="button" onClick={() => onSelectionChange?.(new Set())} className="font-medium text-accent-600 hover:underline">
            {t('common.clearSelection')}
          </button>
        )}
      </div>
    )}
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full min-w-[720px] text-start text-sm">
        <thead>
          <tr className="border-b border-navy-100 text-xs font-semibold uppercase tracking-wide text-navy-400 dark:border-navy-800 dark:text-navy-400">
            {selectable && (
              <th className="w-10 px-3 py-3">
                <input type="checkbox" checked={allSelected} onChange={toggleSelectAll} className="h-4 w-4 rounded border-navy-300 text-accent-600" />
              </th>
            )}
            {columns.map((column) => (
              <th key={column.key} className={`px-3 py-3 text-start ${column.headerClassName ?? ''}`}>
                <button
                  type="button"
                  disabled={!column.sortable}
                  onClick={() => toggleSort(column)}
                  className={`flex items-center gap-1 ${column.sortable ? 'cursor-pointer hover:text-navy-700 dark:hover:text-navy-100' : 'cursor-default'}`}
                >
                  {column.header}
                  {column.sortable &&
                    (sortKey === column.key ? (
                      sortDir === 'asc' ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />
                    ) : (
                      <ArrowUpDown className="h-3 w-3 opacity-40" />
                    ))}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-navy-100 dark:divide-navy-800">
          {isLoading && (
            <tr>
              <td colSpan={columns.length + (selectable ? 1 : 0)} className="px-3 py-8 text-center text-xs text-navy-400">
                {t('common.loading')}
              </td>
            </tr>
          )}
          {!isLoading && sortedRows.length === 0 && (
            <tr>
              <td colSpan={columns.length + (selectable ? 1 : 0)} className="px-3 py-8">
                {emptyState}
              </td>
            </tr>
          )}
          {!isLoading &&
            sortedRows.map((row) => {
              const key = rowKey(row);
              return (
                <tr
                  key={key}
                  onClick={() => onRowClick?.(row)}
                  className={`transition-colors ${onRowClick ? 'cursor-pointer hover:bg-navy-50/70 dark:hover:bg-navy-800/50' : ''}`}
                >
                  {selectable && (
                    <td className="w-10 px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={selectedKeys?.has(key) ?? false}
                        onChange={() => toggleSelectRow(key)}
                        className="h-4 w-4 rounded border-navy-300 text-accent-600"
                      />
                    </td>
                  )}
                  {columns.map((column) => (
                    <td key={column.key} className={`px-3 py-2.5 text-navy-700 dark:text-navy-200 ${column.className ?? ''}`}>
                      {column.render ? column.render(row) : String(column.accessor?.(row) ?? '—')}
                    </td>
                  ))}
                </tr>
              );
            })}
        </tbody>
      </table>
    </div>
    </>
  );
}
