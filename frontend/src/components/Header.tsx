import { Menu, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import LanguageSwitcher from './LanguageSwitcher';
import ThemeToggle from './ThemeToggle';
import { useAppStore } from '@/store/appStore';

interface HeaderProps {
  onOpenMobileSidebar: () => void;
}

export default function Header({ onOpenMobileSidebar }: HeaderProps) {
  const { t } = useTranslation();
  const collapsed = useAppStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useAppStore((s) => s.toggleSidebar);
  const currentProject = useAppStore((s) => s.currentProject);

  return (
    <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-navy-100 bg-white/90 px-4 py-3 backdrop-blur dark:border-navy-800 dark:bg-surface-dark/90">
      <button
        type="button"
        onClick={onOpenMobileSidebar}
        className="flex h-9 w-9 items-center justify-center rounded-lg text-navy-500 hover:bg-navy-50 lg:hidden dark:text-navy-300 dark:hover:bg-navy-800"
        aria-label={t('header.openMenu')}
      >
        <Menu className="h-5 w-5" />
      </button>
      <button
        type="button"
        onClick={toggleSidebar}
        className="hidden h-9 w-9 items-center justify-center rounded-lg text-navy-500 hover:bg-navy-50 lg:flex dark:text-navy-300 dark:hover:bg-navy-800"
        aria-label={t('header.toggleSidebar')}
      >
        {collapsed ? <PanelLeftOpen className="h-[1.125rem] w-[1.125rem]" /> : <PanelLeftClose className="h-[1.125rem] w-[1.125rem]" />}
      </button>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-navy-900 dark:text-white">{t('app.name')}</p>
        {currentProject && <p className="truncate text-xs text-navy-400 dark:text-navy-400">{currentProject.name}</p>}
      </div>

      <div className="flex items-center gap-2">
        <LanguageSwitcher />
        <ThemeToggle />
      </div>
    </header>
  );
}
