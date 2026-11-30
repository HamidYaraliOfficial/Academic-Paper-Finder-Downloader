import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { FolderKanban, Plus } from 'lucide-react';
import type { Project } from '@/types';

interface ProjectSelectorProps {
  projects: Project[];
  currentProject: Project | null;
  onSelect: (project: Project) => void;
}

export default function ProjectSelector({ projects, currentProject, onSelect }: ProjectSelectorProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl2 border border-navy-100 bg-white px-3 py-2 text-sm dark:border-navy-800 dark:bg-surface-dark-card">
      <FolderKanban className="h-4 w-4 shrink-0 text-navy-400" />
      <select
        value={currentProject?.id ?? ''}
        onChange={(e) => {
          const project = projects.find((p) => p.id === e.target.value);
          if (project) onSelect(project);
        }}
        className="min-w-[10rem] flex-1 bg-transparent text-sm font-medium text-navy-700 outline-none dark:text-navy-100"
      >
        {projects.length === 0 && <option value="">{t('dashboard.noProjectSelected')}</option>}
        {projects.map((project) => (
          <option key={project.id} value={project.id}>
            {project.name}
          </option>
        ))}
      </select>
      <button
        type="button"
        onClick={() => navigate('/projects/new')}
        className="flex items-center gap-1 rounded-lg bg-accent-50 px-2.5 py-1.5 text-xs font-medium text-accent-700 hover:bg-accent-100 dark:bg-accent-900/30 dark:text-accent-300"
      >
        <Plus className="h-3.5 w-3.5" />
        {t('nav.newProject')}
      </button>
    </div>
  );
}
