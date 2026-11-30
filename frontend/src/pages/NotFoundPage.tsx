import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { Compass } from 'lucide-react';

export default function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-accent-50 text-accent-600 dark:bg-accent-900/30 dark:text-accent-300">
        <Compass className="h-8 w-8" />
      </div>
      <h1 className="text-2xl font-bold text-navy-900 dark:text-white">{t('notFound.title')}</h1>
      <p className="max-w-sm text-sm text-navy-500 dark:text-navy-300">{t('notFound.message')}</p>
      <Link
        to="/dashboard"
        className="rounded-lg bg-accent-600 px-4 py-2 text-sm font-medium text-white hover:bg-accent-700"
      >
        {t('notFound.backHome')}
      </Link>
    </div>
  );
}
