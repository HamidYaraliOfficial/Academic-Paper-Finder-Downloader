import { Moon, Sun } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useTheme } from '@/contexts/ThemeContext';

export default function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const { t } = useTranslation();

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={t('header.toggleTheme')}
      title={t('header.toggleTheme')}
      className="flex h-9 w-9 items-center justify-center rounded-full border border-navy-100 bg-white text-navy-500 transition-colors hover:bg-navy-50 dark:border-navy-800 dark:bg-navy-900 dark:text-navy-200 dark:hover:bg-navy-800"
    >
      {theme === 'dark' ? <Sun className="h-[1.125rem] w-[1.125rem]" /> : <Moon className="h-[1.125rem] w-[1.125rem]" />}
    </button>
  );
}
