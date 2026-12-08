import { useState, useCallback } from 'react';
import en from '../i18n/en.json';
import gu from '../i18n/gu.json';
import hi from '../i18n/hi.json';
import kn from '../i18n/kn.json';
import { LanguageContext } from './useLanguage';

const translations = { en, gu, hi, kn };

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(() => {
    const saved = localStorage.getItem('language');
    return saved && translations[saved] ? saved : 'en';
  });

  const t = useCallback((key) => {
    const keys = key.split('.');
    const resolveFrom = (dict) => {
      let cur = dict;
      for (const k of keys) {
        if (cur && typeof cur === 'object') {
          cur = cur[k];
        } else {
          return undefined;
        }
      }
      return cur;
    };
    const localized = resolveFrom(translations[language]);
    if (localized !== undefined && localized !== '') return localized;
    const fallbackEn = resolveFrom(translations.en);
    return fallbackEn !== undefined && fallbackEn !== '' ? fallbackEn : key;
  }, [language]);

  const switchLanguage = (lang) => {
    const nextLang = translations[lang] ? lang : 'en';
    setLanguage(nextLang);
    localStorage.setItem('language', nextLang);
  };

  return (
    <LanguageContext.Provider value={{ language, t, switchLanguage }}>
      {children}
    </LanguageContext.Provider>
  );
}
