import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { Loader2, UploadCloud, ClipboardList, Link2 } from 'lucide-react';
import FileDropzone from '@/components/FileDropzone';
import EmptyState from '@/components/EmptyState';
import ProjectSelector from '@/components/ProjectSelector';
import { useCurrentProject } from '@/hooks/useCurrentProject';
import { addManualReference, emitToast, importPastedReferences, importReferenceFiles } from '@/services/apiClient';

export default function ImportReferencesPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { projects, currentProject, setCurrentProject, loading } = useCurrentProject();

  const [files, setFiles] = useState<File[]>([]);
  const [pastedText, setPastedText] = useState('');
  const [doi, setDoi] = useState('');
  const [titleEntry, setTitleEntry] = useState('');
  const [urlEntry, setUrlEntry] = useState('');
  const [busy, setBusy] = useState<'files' | 'paste' | 'manual' | null>(null);

  async function handleImportFiles() {
    if (!currentProject || files.length === 0) return;
    setBusy('files');
    const result = await importReferenceFiles(currentProject.id, files);
    setBusy(null);
    if (result) {
      emitToast({ type: 'success', message: 'import.importedToast' });
      setFiles([]);
      navigate('/references');
    }
  }

  async function handleImportPasted() {
    if (!currentProject || !pastedText.trim()) return;
    setBusy('paste');
    const result = await importPastedReferences(currentProject.id, pastedText.trim());
    setBusy(null);
    if (result) {
      emitToast({ type: 'success', message: 'import.importedToast' });
      setPastedText('');
      navigate('/references');
    }
  }

  async function handleAddManual() {
    if (!currentProject || (!doi.trim() && !titleEntry.trim() && !urlEntry.trim())) return;
    setBusy('manual');
    const result = await addManualReference(currentProject.id, {
      doi: doi.trim() || undefined,
      title: titleEntry.trim() || undefined,
      url: urlEntry.trim() || undefined,
    });
    setBusy(null);
    if (result) {
      emitToast({ type: 'success', message: 'import.manualAddedToast' });
      setDoi('');
      setTitleEntry('');
      setUrlEntry('');
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('import.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('import.subtitle')}</p>
        </div>
        {!loading && projects.length > 0 && (
          <ProjectSelector projects={projects} currentProject={currentProject} onSelect={setCurrentProject} />
        )}
      </div>

      {!loading && !currentProject && (
        <EmptyState
          icon={UploadCloud}
          title={t('import.noProjectWarning')}
          action={
            <button
              type="button"
              onClick={() => navigate('/projects/new')}
              className="mt-2 rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-700"
            >
              {t('import.goCreateProject')}
            </button>
          }
        />
      )}

      {currentProject && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <section className="card p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-navy-800 dark:text-navy-100">
              <UploadCloud className="h-4 w-4 text-accent-600" />
              {t('newProject.dropSection')}
            </h3>
            <FileDropzone files={files} onFilesChange={setFiles} accept=".pdf,.docx,.txt,.bib,.ris,.enw,.csv,.json" />
            <button
              type="button"
              onClick={handleImportFiles}
              disabled={busy === 'files' || files.length === 0}
              className="mt-3 flex items-center gap-2 rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-700 disabled:opacity-50"
            >
              {busy === 'files' && <Loader2 className="h-4 w-4 animate-spin" />}
              {t('import.importFilesBtn')}
            </button>
          </section>

          <section className="card p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-navy-800 dark:text-navy-100">
              <ClipboardList className="h-4 w-4 text-accent-600" />
              {t('import.pasteLabel')}
            </h3>
            <textarea
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              placeholder={t('import.pastePlaceholder')}
              rows={8}
              className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
            />
            <button
              type="button"
              onClick={handleImportPasted}
              disabled={busy === 'paste' || !pastedText.trim()}
              className="mt-3 flex items-center gap-2 rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-700 disabled:opacity-50"
            >
              {busy === 'paste' && <Loader2 className="h-4 w-4 animate-spin" />}
              {t('import.importPastedBtn')}
            </button>
          </section>

          <section className="card p-5 lg:col-span-2">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-navy-800 dark:text-navy-100">
              <Link2 className="h-4 w-4 text-accent-600" />
              {t('newProject.doiSection')}
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <input
                value={doi}
                onChange={(e) => setDoi(e.target.value)}
                placeholder={t('import.doiLabel')}
                dir="ltr"
                className="ltr-token rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
              />
              <input
                value={titleEntry}
                onChange={(e) => setTitleEntry(e.target.value)}
                placeholder={t('import.titleLabel')}
                className="rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
              />
              <input
                value={urlEntry}
                onChange={(e) => setUrlEntry(e.target.value)}
                placeholder={t('import.urlLabel')}
                dir="ltr"
                className="ltr-token rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
              />
            </div>
            <button
              type="button"
              onClick={handleAddManual}
              disabled={busy === 'manual' || (!doi.trim() && !titleEntry.trim() && !urlEntry.trim())}
              className="mt-3 flex items-center gap-2 rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800 disabled:opacity-50 dark:bg-accent-600 dark:hover:bg-accent-700"
            >
              {busy === 'manual' && <Loader2 className="h-4 w-4 animate-spin" />}
              {t('import.addManualBtn')}
            </button>
          </section>
        </div>
      )}
    </div>
  );
}
