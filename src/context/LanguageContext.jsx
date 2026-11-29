import { createContext, useContext, useState, useCallback } from 'react';
import en from '../i18n/en.json';
import gu from '../i18n/gu.json';
import hi from '../i18n/hi.json';
import kn from '../i18n/kn.json';

const translations = { en, gu, hi, kn };
const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(() => {
    const saved = localStorage.getItem('language');
    return saved && translations[saved] ? saved : 'en';
  });

  const t = useCallback((key) => {
    const keys = key.split('.');
    let value = translations[language] || translations.en;
    for (const k of keys) {
      if (value && typeof value === 'object') {
        value = value[k];
      } else {
        return key;
      }
    }
    return value || key;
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

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) throw new Error('useLanguage must be used within LanguageProvider');
  return context;
}
