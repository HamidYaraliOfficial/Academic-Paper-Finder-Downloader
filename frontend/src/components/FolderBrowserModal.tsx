import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Folder, FolderPlus, ChevronLeft, X, HardDrive, Check } from 'lucide-react';
import { browseFolders, createFolder, type FolderEntry } from '@/services/apiClient';

interface FolderBrowserModalProps {
  initialPath?: string;
  onSelect: (path: string) => void;
  onClose: () => void;
}

/**
 * A server-side folder browser dialog: lets the user navigate real
 * directories on their own computer (the backend runs locally, so this is
 * safe) and pick one as the project's output directory, instead of having
 * to type a path by hand.
 */
export default function FolderBrowserModal({ initialPath, onSelect, onClose }: FolderBrowserModalProps) {
  const { t } = useTranslation();
  const [currentPath, setCurrentPath] = useState<string>(initialPath || '');
  const [parentPath, setParentPath] = useState<string | null>(null);
  const [folders, setFolders] = useState<FolderEntry[]>([]);
  const [drives, setDrives] = useState<FolderEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [creatingFolder, setCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');

  async function load(path?: string) {
    setLoading(true);
    const result = await browseFolders(path);
    if (result) {
      setCurrentPath(result.current_path);
      setParentPath(result.parent_path);
      setFolders(result.folders);
      setDrives(result.drives);
    }
    setLoading(false);
  }

  useEffect(() => {
    load(initialPath || undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleCreateFolder() {
    if (!newFolderName.trim()) return;
    const created = await createFolder(currentPath, newFolderName.trim());
    if (created) {
      setNewFolderName('');
      setCreatingFolder(false);
      load(currentPath);
    }
  }

  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center bg-navy-950/60 p-4">
      <div className="card flex max-h-[80vh] w-full max-w-lg flex-col overflow-hidden">
        <div className="flex items-center justify-between border-b border-navy-100 px-4 py-3 dark:border-navy-800">
          <h3 className="text-sm font-semibold text-navy-900 dark:text-white">{t('newProject.chooseFolder')}</h3>
          <button type="button" onClick={onClose} className="rounded-full p-1 text-navy-400 hover:bg-navy-50 dark:hover:bg-navy-800">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="ltr-token border-b border-navy-100 px-4 py-2 text-xs text-navy-500 dark:border-navy-800 dark:text-navy-300" dir="ltr">
          {currentPath}
        </div>

        {drives.length > 0 && (
          <div className="flex gap-2 border-b border-navy-100 px-4 py-2 dark:border-navy-800">
            {drives.map((d) => (
              <button
                key={d.path}
                type="button"
                onClick={() => load(d.path)}
                className="flex items-center gap-1 rounded-lg border border-navy-200 px-2 py-1 text-xs hover:bg-navy-50 dark:border-navy-700 dark:hover:bg-navy-800"
              >
                <HardDrive className="h-3.5 w-3.5" /> {d.name}
              </button>
            ))}
          </div>
        )}

        <div className="flex-1 overflow-y-auto px-2 py-2">
          {loading ? (
            <div className="flex h-40 items-center justify-center text-xs text-navy-400">{t('common.loading')}</div>
          ) : (
            <ul className="flex flex-col gap-0.5">
              {parentPath && (
                <li>
                  <button
                    type="button"
                    onClick={() => load(parentPath)}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-navy-600 hover:bg-navy-50 dark:text-navy-200 dark:hover:bg-navy-800"
                  >
                    <ChevronLeft className="h-4 w-4" /> {t('common.back')}
                  </button>
                </li>
              )}
              {folders.length === 0 && !parentPath && (
                <li className="px-3 py-6 text-center text-xs text-navy-400">{t('common.noData')}</li>
              )}
              {folders.map((f) => (
                <li key={f.path}>
                  <button
                    type="button"
                    onClick={() => load(f.path)}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-navy-700 hover:bg-navy-50 dark:text-navy-100 dark:hover:bg-navy-800"
                  >
                    <Folder className="h-4 w-4 text-accent-500" />
                    <span className="truncate">{f.name}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="flex items-center gap-2 border-t border-navy-100 px-4 py-3 dark:border-navy-800">
          {creatingFolder ? (
            <>
              <input
                autoFocus
                value={newFolderName}
                onChange={(e) => setNewFolderName(e.target.value)}
                placeholder={t('newProject.newFolderName')}
                className="flex-1 rounded-lg border border-navy-200 bg-white px-2 py-1.5 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
              />
              <button type="button" onClick={handleCreateFolder} className="btn-primary px-3 py-1.5 text-xs">
                {t('common.create')}
              </button>
              <button type="button" onClick={() => setCreatingFolder(false)} className="px-3 py-1.5 text-xs text-navy-500">
                {t('common.cancel')}
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={() => setCreatingFolder(true)}
                className="flex items-center gap-1 rounded-lg border border-navy-200 px-3 py-1.5 text-xs hover:bg-navy-50 dark:border-navy-700 dark:hover:bg-navy-800"
              >
                <FolderPlus className="h-3.5 w-3.5" /> {t('newProject.newFolder')}
              </button>
              <div className="flex-1" />
              <button type="button" onClick={onClose} className="px-3 py-1.5 text-xs text-navy-500">
                {t('common.cancel')}
              </button>
              <button
                type="button"
                onClick={() => onSelect(currentPath)}
                className="btn-primary flex items-center gap-1 px-3 py-1.5 text-xs"
              >
                <Check className="h-3.5 w-3.5" /> {t('newProject.selectThisFolder')}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
