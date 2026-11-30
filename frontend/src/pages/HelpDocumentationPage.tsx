import { useTranslation } from 'react-i18next';
import { BookOpenText, FileText, LifeBuoy, Rocket, Settings2, Wrench } from 'lucide-react';

const DOC_LINKS: { key: string; icon: typeof FileText; path: string }[] = [
  { key: 'userGuideFa', icon: FileText, path: '../docs/USER_GUIDE_FA.md' },
  { key: 'userGuideEn', icon: FileText, path: '../docs/USER_GUIDE_EN.md' },
  { key: 'installGuide', icon: Settings2, path: '../docs/INSTALLATION_EN.md' },
  { key: 'apiGuide', icon: BookOpenText, path: '../docs/API_DOCUMENTATION.md' },
  { key: 'troubleshooting', icon: Wrench, path: '../docs/TROUBLESHOOTING.md' },
];

export default function HelpDocumentationPage() {
  const { t } = useTranslation();

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <div>
        <h1 className="text-xl font-bold text-navy-900 dark:text-white">{t('help.title')}</h1>
        <p className="text-sm text-navy-400 dark:text-navy-400">{t('help.subtitle')}</p>
      </div>

      <section className="card p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-navy-800 dark:text-navy-100">
          <Rocket className="h-4 w-4 text-accent-600" />
          {t('help.quickStartTitle')}
        </h3>
        <ol className="flex flex-col gap-2 text-sm text-navy-600 dark:text-navy-300">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <li key={n} className="flex items-start gap-2">
              <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent-50 text-[11px] font-semibold text-accent-700 dark:bg-accent-900/30 dark:text-accent-300">
                {n}
              </span>
              <span>{t(`help.quickStart${n}`)}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="card p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-navy-800 dark:text-navy-100">
          <BookOpenText className="h-4 w-4 text-accent-600" />
          {t('help.documentsTitle')}
        </h3>
        <ul className="flex flex-col gap-2">
          {DOC_LINKS.map((doc) => (
            <li key={doc.key}>
              <a
                href={doc.path}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-2 rounded-lg border border-navy-100 px-3 py-2 text-sm text-navy-600 hover:bg-navy-50 dark:border-navy-800 dark:text-navy-300 dark:hover:bg-navy-800"
              >
                <doc.icon className="h-4 w-4 text-navy-400" />
                {t(`help.${doc.key}`)}
              </a>
            </li>
          ))}
        </ul>
      </section>

      <section className="card p-5">
        <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-navy-800 dark:text-navy-100">
          <LifeBuoy className="h-4 w-4 text-accent-600" />
          {t('help.supportTitle')}
        </h3>
        <p className="text-sm text-navy-500 dark:text-navy-300">{t('help.supportText')}</p>
      </section>
    </div>
  );
}
