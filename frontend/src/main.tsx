import React from 'react';
import { createRoot } from 'react-dom/client';
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import id from './locales/id/translation.json';
import en from './locales/en/translation.json';
import App from './App';
import './style.css';

let savedLanguage = 'id';
try { savedLanguage = localStorage.getItem('lc-lang') || 'id'; } catch { /* Storage may be disabled by the browser. */ }

void i18n.use(initReactI18next).init({
  resources: { id: { translation: id }, en: { translation: en } },
  lng: savedLanguage,
  fallbackLng: 'id',
  interpolation: { escapeValue: false },
});

const root = document.getElementById('root');
if (root) createRoot(root).render(<React.StrictMode><App /></React.StrictMode>);
