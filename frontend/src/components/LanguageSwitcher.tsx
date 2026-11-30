import { Globe2 } from 'lucide-react';
import { useLanguage } from '@/contexts/LanguageContext';

export default function LanguageSwitcher() {
  const { language, setLanguage } = useLanguage();

  return (
    <div className="flex items-center gap-1 rounded-full border border-navy-100 bg-white p-1 text-xs font-medium dark:border-navy-800 dark:bg-navy-900">
      <Globe2 className="mx-1 h-4 w-4 text-navy-400" />
      <button
        type="button"
        onClick={() => setLanguage('fa')}
        className={`rounded-full px-2.5 py-1 transition-colors ${
          language === 'fa' ? 'bg-accent-600 text-white' : 'text-navy-500 hover:bg-navy-50 dark:hover:bg-navy-800'
        }`}
      >
        فارسی
      </button>
      <button
        type="button"
        onClick={() => setLanguage('en')}
        className={`rounded-full px-2.5 py-1 transition-colors ${
          language === 'en' ? 'bg-accent-600 text-white' : 'text-navy-500 hover:bg-navy-50 dark:hover:bg-navy-800'
        }`}
      >
        English
      </button>
    </div>
  );
}
