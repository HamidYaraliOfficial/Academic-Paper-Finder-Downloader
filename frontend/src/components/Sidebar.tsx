import { NavLink } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  LayoutDashboard,
  FolderPlus,
  FolderKanban,
  UploadCloud,
  Library,
  SearchCheck,
  DownloadCloud,
  History,
  BarChart3,
  BookMarked,
  Plug,
  Settings as SettingsIcon,
  HelpCircle,
  X,
} from 'lucide-react';
import clsx from 'clsx';
import { useAppStore } from '@/store/appStore';

interface NavItem {
  to: string;
  icon: typeof LayoutDashboard;
  labelKey: string;
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard', icon: LayoutDashboard, labelKey: 'nav.dashboard' },
  { to: '/projects', icon: FolderKanban, labelKey: 'nav.projects' },
  { to: '/projects/new', icon: FolderPlus, labelKey: 'nav.newProject' },
  { to: '/import', icon: UploadCloud, labelKey: 'nav.importReferences' },
  { to: '/references', icon: Library, labelKey: 'nav.referenceLibrary' },
  { to: '/search', icon: SearchCheck, labelKey: 'nav.searchEngine' },
  { to: '/downloads', icon: DownloadCloud, labelKey: 'nav.downloadManager' },
  { to: '/downloads/history', icon: History, labelKey: 'nav.downloadHistory' },
  { to: '/reports', icon: BarChart3, labelKey: 'nav.reportsAnalytics' },
  { to: '/library', icon: BookMarked, labelKey: 'nav.localLibrary' },
  { to: '/sources', icon: Plug, labelKey: 'nav.customSources' },
  { to: '/settings', icon: SettingsIcon, labelKey: 'nav.settings' },
  { to: '/help', icon: HelpCircle, labelKey: 'nav.help' },
];

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export default function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const { t } = useTranslation();
  const collapsed = useAppStore((s) => s.sidebarCollapsed);

  const content = (
    <div className="flex h-full flex-col bg-navy-950 text-navy-100">
      <div className="flex items-center gap-2 px-4 py-5">
        <img src="/logo.svg" alt="" className="h-8 w-8 shrink-0 rounded-lg bg-white/5 p-1" onError={(e) => (e.currentTarget.style.display = 'none')} />
        {!collapsed && (
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-white">{t('app.nameShort')}</p>
            <p className="truncate text-[10px] text-navy-400">{t('app.tagline')}</p>
          </div>
        )}
        <button
          type="button"
          onClick={onCloseMobile}
          className="ms-auto flex h-8 w-8 items-center justify-center rounded-lg text-navy-300 hover:bg-white/5 lg:hidden"
          aria-label={t('common.close')}
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto scrollbar-thin px-2 pb-4">
        <ul className="flex flex-col gap-0.5">
          {NAV_ITEMS.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                onClick={onCloseMobile}
                className={({ isActive }) =>
                  clsx(
                    'flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors',
                    isActive ? 'bg-accent-600 text-white shadow-sm' : 'text-navy-300 hover:bg-white/5 hover:text-white',
                  )
                }
                title={collapsed ? t(item.labelKey) : undefined}
              >
                <item.icon className="h-[1.125rem] w-[1.125rem] shrink-0" />
                {!collapsed && <span className="truncate">{t(item.labelKey)}</span>}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {!collapsed && (
        <div className="border-t border-white/10 px-4 py-3 text-[10px] text-navy-400">{t('app.authorCredit')}</div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop */}
      <aside className={clsx('hidden shrink-0 transition-all duration-200 lg:block', collapsed ? 'w-[72px]' : 'w-64')}>
        {content}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-navy-950/60" onClick={onCloseMobile} />
          <div className="absolute inset-y-0 start-0 w-72 shadow-xl">{content}</div>
        </div>
      )}
    </>
  );
}
