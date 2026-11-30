import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { FolderKanban, Plus, Trash2, FolderOpen } from 'lucide-react';
import EmptyState from '@/components/EmptyState';
import ConfirmDialog from '@/components/ConfirmDialog';
import { deleteProject, emitToast, getProjects } from '@/services/apiClient';
import type { Project } from '@/types';
import { useAppStore } from '@/store/appStore';
import { useLanguage } from '@/contexts/LanguageContext';
import { formatNumber } from '@/utils/format';

export default function ProjectsPage() {
  const { t } = useTranslation();
  const { language } = useLanguage();
  const navigate = useNavigate();
  const setCurrentProject = useAppStore((s) => s.setCurrentProject);
  const currentProject = useAppStore((s) => s.currentProject);

  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    const data = await getProjects();
    setProjects(data ?? []);
    setLoading(false);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleDelete() {
    if (!confirmDeleteId) return;
    const ok = await deleteProject(confirmDeleteId);
    if (ok !== null) {
      setProjects((prev) => prev.filter((p) => p.id !== confirmDeleteId));
      if (currentProject?.id === confirmDeleteId) setCurrentProject(null);
      emitToast({ type: 'success', message: 'projects.deleteSuccess' });
    }
    setConfirmDeleteId(null);
  }

  function openProject(project: Project) {
    setCurrentProject(project);
    navigate('/references');
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('projects.title')}</h1>
          <p className="text-sm text-navy-400 dark:text-navy-400">{t('projects.subtitle')}</p>
        </div>
        <button
          type="button"
          onClick={() => navigate('/projects/new')}
          className="flex items-center gap-1.5 rounded-lg bg-accent-600 px-4 py-2 text-sm font-semibold text-white hover:bg-accent-700"
        >
          <Plus className="h-4 w-4" /> {t('nav.newProject')}
        </button>
      </div>

      {loading && <div className="text-center text-xs text-navy-400">{t('common.loading')}</div>}

      {!loading && projects.length === 0 && (
        <EmptyState icon={FolderKanban} title={t('projects.noProjects')} description={t('projects.noProjectsHint')} />
      )}

      {!loading && projects.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map((project) => (
            <div
              key={project.id}
              className={`card flex flex-col gap-3 p-4 ${currentProject?.id === project.id ? 'ring-2 ring-accent-500' : ''}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="truncate text-sm font-semibold text-navy-900 dark:text-white">{project.name}</h3>
                  {project.description && (
                    <p className="mt-0.5 line-clamp-2 text-xs text-navy-400">{project.description}</p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    setConfirmDeleteId(project.id);
                  }}
                  className="shrink-0 rounded-lg p-1.5 text-navy-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-900/30"
                  title={t('projects.delete')}
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <p className="ltr-token truncate text-xs text-navy-400" dir="ltr">
                {project.output_directory}
              </p>

              <div className="grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-lg bg-navy-50 py-1.5 dark:bg-navy-900/40">
                  <div className="font-semibold text-navy-800 dark:text-navy-100">
                    {formatNumber(project.reference_count ?? 0, language)}
                  </div>
                  <div className="text-navy-400">{t('projects.references')}</div>
                </div>
                <div className="rounded-lg bg-emerald-50 py-1.5 dark:bg-emerald-900/20">
                  <div className="font-semibold text-emerald-700 dark:text-emerald-300">
                    {formatNumber(project.downloaded_count ?? 0, language)}
                  </div>
                  <div className="text-navy-400">{t('projects.downloaded')}</div>
                </div>
                <div className="rounded-lg bg-red-50 py-1.5 dark:bg-red-900/20">
                  <div className="font-semibold text-red-600 dark:text-red-300">
                    {formatNumber(project.failed_count ?? 0, language)}
                  </div>
                  <div className="text-navy-400">{t('projects.failed')}</div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => openProject(project)}
                className="flex items-center justify-center gap-1.5 rounded-lg border border-navy-200 py-2 text-xs font-medium text-navy-600 hover:bg-navy-50 dark:border-navy-700 dark:text-navy-200 dark:hover:bg-navy-800"
              >
                <FolderOpen className="h-3.5 w-3.5" /> {t('projects.open')}
              </button>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={!!confirmDeleteId}
        danger
        title={t('projects.confirmDeleteTitle')}
        description={t('projects.confirmDeleteDesc')}
        onConfirm={handleDelete}
        onCancel={() => setConfirmDeleteId(null)}
      />
    </div>
  );
}
