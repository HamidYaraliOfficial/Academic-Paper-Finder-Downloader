import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { Loader2, FolderOpen } from 'lucide-react';
import FileDropzone from '@/components/FileDropzone';
import FolderBrowserModal from '@/components/FolderBrowserModal';
import {
  addManualReference,
  createProject,
  importPastedReferences,
  importReferenceFiles,
  listProviders,
} from '@/services/apiClient';
import { emitToast } from '@/services/apiClient';
import type { PreferredVersion, Provider } from '@/types';
import { useAppStore } from '@/store/appStore';

const VERSION_OPTIONS: PreferredVersion[] = ['best_available', 'published', 'accepted_manuscript', 'preprint', 'ask'];

export default function NewProjectPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const setCurrentProject = useAppStore((s) => s.setCurrentProject);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [outputDirectory, setOutputDirectory] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [pastedText, setPastedText] = useState('');
  const [doi, setDoi] = useState('');
  const [titleEntry, setTitleEntry] = useState('');
  const [urlEntry, setUrlEntry] = useState('');
  const [preferredVersion, setPreferredVersion] = useState<PreferredVersion>('best_available');
  const [providers, setProviders] = useState<Provider[]>([]);
  const [selectedProviders, setSelectedProviders] = useState<Set<string>>(new Set());
  const [submitting, setSubmitting] = useState(false);
  const [nameError, setNameError] = useState('');
  const [folderPickerOpen, setFolderPickerOpen] = useState(false);

  useEffect(() => {
    (async () => {
      const list = await listProviders();
      if (list) {
        setProviders(list);
        setSelectedProviders(new Set(list.filter((p) => p.enabled).map((p) => p.id)));
      }
    })();
  }, []);

  const toggleProvider = (id: string) => {
    setSelectedProviders((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) {
      setNameError(t('newProject.nameRequired'));
      return;
    }
    setNameError('');
    setSubmitting(true);

    const project = await createProject({
      name: name.trim(),
      description: description.trim() || undefined,
      output_directory: outputDirectory.trim() || undefined,
      // Settings that influence search/download defaults for this project.
      // (Backend may ignore unsupported fields gracefully.)
      preferred_version: preferredVersion,
      selected_providers: Array.from(selectedProviders),
    });

    if (!project) {
      setSubmitting(false);
      return;
    }

    setCurrentProject(project);
    emitToast({ type: 'success', message: 'newProject.successToast' });

    const tasks: Promise<unknown>[] = [];
    if (files.length > 0) tasks.push(importReferenceFiles(project.id, files));
    if (pastedText.trim()) tasks.push(importPastedReferences(project.id, pastedText.trim()));
    if (doi.trim() || titleEntry.trim() || urlEntry.trim()) {
      tasks.push(
        addManualReference(project.id, {
          doi: doi.trim() || undefined,
          title: titleEntry.trim() || undefined,
          url: urlEntry.trim() || undefined,
        }),
      );
    }
    if (tasks.length > 0) await Promise.all(tasks);

    setSubmitting(false);
    navigate('/references');
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <div>
        <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('newProject.title')}</h1>
        <p className="text-sm text-navy-400 dark:text-navy-400">{t('newProject.subtitle')}</p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-6">
        <section className="card grid grid-cols-1 gap-4 p-5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('newProject.fieldName')}</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t('newProject.fieldNamePlaceholder')}
              className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
            />
            {nameError && <p className="mt-1 text-xs text-red-600">{nameError}</p>}
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('newProject.fieldDescription')}</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder={t('newProject.fieldDescriptionPlaceholder')}
              rows={2}
              className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('newProject.fieldOutputDir')}</label>
            <div className="flex gap-2">
              <input
                value={outputDirectory}
                onChange={(e) => setOutputDirectory(e.target.value)}
                placeholder={t('newProject.fieldOutputDirPlaceholder')}
                dir="ltr"
                className="ltr-token w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
              />
              <button
                type="button"
                onClick={() => setFolderPickerOpen(true)}
                className="flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-600 hover:bg-navy-50 dark:border-navy-700 dark:text-navy-200 dark:hover:bg-navy-800"
              >
                <FolderOpen className="h-4 w-4" /> {t('newProject.browseFolder')}
              </button>
            </div>
          </div>
        </section>

        <section className="card p-5">
          <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('newProject.dropSection')}</h3>
          <FileDropzone
            files={files}
            onFilesChange={setFiles}
            accept=".pdf,.docx,.txt,.bib,.ris,.enw,.csv,.json"
            hint={t('newProject.dropzoneHint')}
          />
        </section>

        <section className="card p-5">
          <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('newProject.pasteSection')}</h3>
          <textarea
            value={pastedText}
            onChange={(e) => setPastedText(e.target.value)}
            placeholder={t('newProject.pastePlaceholder')}
            rows={6}
            className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
          />
        </section>

        <section className="card grid grid-cols-1 gap-4 p-5 sm:grid-cols-3">
          <h3 className="sm:col-span-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('newProject.doiSection')}</h3>
          <div>
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('newProject.doiLabel')}</label>
            <input
              value={doi}
              onChange={(e) => setDoi(e.target.value)}
              placeholder={t('newProject.doiPlaceholder')}
              dir="ltr"
              className="ltr-token w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('newProject.titleFieldLabel')}</label>
            <input
              value={titleEntry}
              onChange={(e) => setTitleEntry(e.target.value)}
              placeholder={t('newProject.titleFieldPlaceholder')}
              className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-navy-500 dark:text-navy-300">{t('newProject.urlLabel')}</label>
            <input
              value={urlEntry}
              onChange={(e) => setUrlEntry(e.target.value)}
              placeholder={t('newProject.urlPlaceholder')}
              dir="ltr"
              className="ltr-token w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm outline-none focus:border-accent-500 dark:border-navy-700 dark:bg-navy-900"
            />
          </div>
        </section>

        <section className="card p-5">
          <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('newProject.preferredVersion')}</h3>
          <div className="flex flex-wrap gap-2">
            {VERSION_OPTIONS.map((version) => (
              <button
                key={version}
                type="button"
                onClick={() => setPreferredVersion(version)}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition-colors ${
                  preferredVersion === version
                    ? 'border-accent-600 bg-accent-600 text-white'
                    : 'border-navy-200 text-navy-600 hover:bg-navy-50 dark:border-navy-700 dark:text-navy-300'
                }`}
              >
                {t(`preferredVersion.${version}`)}
              </button>
            ))}
          </div>
        </section>

        <section className="card p-5">
          <h3 className="mb-3 text-sm font-semibold text-navy-800 dark:text-navy-100">{t('newProject.providersSection')}</h3>
          {providers.length === 0 ? (
            <p className="text-xs text-navy-400">{t('common.loading')}</p>
          ) : (
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {providers.map((provider) => (
                <label key={provider.id} className="flex items-center gap-2 rounded-lg border border-navy-100 px-3 py-2 text-xs dark:border-navy-800">
                  <input
                    type="checkbox"
                    checked={selectedProviders.has(provider.id)}
                    onChange={() => toggleProvider(provider.id)}
                    className="h-4 w-4 rounded border-navy-300 text-accent-600"
                  />
                  <span className="truncate text-navy-700 dark:text-navy-200">{provider.name}</span>
                </label>
              ))}
            </div>
          )}
        </section>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="flex items-center gap-2 rounded-lg bg-accent-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-60"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {submitting ? t('newProject.creating') : t('newProject.submit')}
          </button>
        </div>
      </form>

      {folderPickerOpen && (
        <FolderBrowserModal
          initialPath={outputDirectory || undefined}
          onClose={() => setFolderPickerOpen(false)}
          onSelect={(path) => {
            setOutputDirectory(path);
            setFolderPickerOpen(false);
          }}
        />
      )}
    </div>
  );
}
