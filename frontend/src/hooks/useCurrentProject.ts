import { useCallback, useEffect, useState } from 'react';
import { getProjects } from '@/services/apiClient';
import { useAppStore, getStoredProjectId } from '@/store/appStore';
import type { Project } from '@/types';

/**
 * Loads the user's projects and keeps a single "current project" selected
 * (persisted to localStorage) that every project-scoped page reads from.
 */
export function useCurrentProject() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const currentProject = useAppStore((s) => s.currentProject);
  const setCurrentProject = useAppStore((s) => s.setCurrentProject);

  const refresh = useCallback(async () => {
    setLoading(true);
    const data = await getProjects();
    const list = data ?? [];
    setProjects(list);
    setLoading(false);

    if (list.length === 0) {
      setCurrentProject(null);
      return;
    }
    const storedId = getStoredProjectId();
    const existingStillValid = currentProject && list.some((p) => p.id === currentProject.id);
    if (existingStillValid) return;
    const stored = storedId ? list.find((p) => p.id === storedId) : undefined;
    setCurrentProject(stored ?? list[0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return { projects, currentProject, setCurrentProject, loading, refresh };
}
