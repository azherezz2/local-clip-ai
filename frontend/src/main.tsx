import React from 'react';
import { createRoot } from 'react-dom/client';
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import id from './locales/id/translation.json';
import en from './locales/en/translation.json';
import App from './App';
import './style.css';

let language = 'id';
try { language = localStorage.getItem('lc-lang') || 'id'; } catch { /* Browser storage may be unavailable. */ }

i18n.use(initReactI18next).init({
  resources: { id: { translation: id }, en: { translation: en } },
  lng: language,
  fallbackLng: 'id',
  interpolation: { escapeValue: false },
  initImmediate: false,
});

const rootElement = document.getElementById('root');
if (!rootElement) throw new Error('Missing #root element');
createRoot(rootElement).render(<React.StrictMode><App /></React.StrictMode>);
