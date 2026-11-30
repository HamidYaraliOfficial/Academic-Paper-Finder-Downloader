import { create } from 'zustand';
import type { Project } from '@/types';

interface AppState {
  currentProject: Project | null;
  setCurrentProject: (project: Project | null) => void;
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  setSidebarCollapsed: (value: boolean) => void;
}

const PROJECT_STORAGE_KEY = 'apfd.currentProjectId';

export const useAppStore = create<AppState>((set) => ({
  currentProject: null,
  setCurrentProject: (project) => {
    if (project) window.localStorage.setItem(PROJECT_STORAGE_KEY, project.id);
    else window.localStorage.removeItem(PROJECT_STORAGE_KEY);
    set({ currentProject: project });
  },
  sidebarCollapsed: window.innerWidth < 1024,
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setSidebarCollapsed: (value) => set({ sidebarCollapsed: value }),
}));

export function getStoredProjectId(): string | null {
  return window.localStorage.getItem(PROJECT_STORAGE_KEY);
}
