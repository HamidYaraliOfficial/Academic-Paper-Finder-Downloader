import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { applyDocumentDirection, getStoredLanguage } from '@/i18n';

export type AppLanguage = 'fa' | 'en';

interface LanguageContextValue {
  language: AppLanguage;
  direction: 'rtl' | 'ltr';
  setLanguage: (lang: AppLanguage) => void;
}

const LanguageContext = createContext<LanguageContextValue | undefined>(undefined);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const { i18n } = useTranslation();
  const [language, setLanguageState] = useState<AppLanguage>(getStoredLanguage());

  useEffect(() => {
    applyDocumentDirection(language);
  }, [language]);

  const setLanguage = (lang: AppLanguage) => {
    i18n.changeLanguage(lang);
    setLanguageState(lang);
    applyDocumentDirection(lang);
  };

  const value = useMemo<LanguageContextValue>(
    () => ({ language, direction: language === 'fa' ? 'rtl' : 'ltr', setLanguage }),
    [language],
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error('useLanguage must be used within a LanguageProvider');
  return ctx;
}
