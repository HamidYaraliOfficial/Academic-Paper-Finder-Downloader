import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import fa from '@/locales/fa.json';
import en from '@/locales/en.json';

const STORAGE_KEY = 'apfd.language';

export function getStoredLanguage(): 'fa' | 'en' {
  const stored = window.localStorage.getItem(STORAGE_KEY);
  return stored === 'en' ? 'en' : 'fa';
}

export function applyDocumentDirection(lang: 'fa' | 'en') {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
}

i18n.use(initReactI18next).init({
  resources: {
    fa: { translation: fa },
    en: { translation: en },
  },
  lng: getStoredLanguage(),
  fallbackLng: 'fa',
  interpolation: { escapeValue: false },
  returnNull: false,
});

i18n.on('languageChanged', (lng) => {
  window.localStorage.setItem(STORAGE_KEY, lng);
  applyDocumentDirection(lng === 'en' ? 'en' : 'fa');
});

applyDocumentDirection(getStoredLanguage());

export default i18n;
