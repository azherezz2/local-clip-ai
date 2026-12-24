import React from 'react';
import { createRoot } from 'react-dom/client';
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import id from './locales/id/translation.json';
import en from './locales/en/translation.json';
import App from './App';
import './style.css';

function readLanguage() {
  try {
    return localStorage.getItem('lc-lang') || 'id';
  } catch {
    return 'id';
  }
}

class AppErrorBoundary extends React.Component<React.PropsWithChildren, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <main className="startup-error" role="alert">
          <div className="startup-error-card">
            <div className="eyebrow">LOCAL CLIPPER</div>
            <h1>Frontend gagal dimuat</h1>
            <p>Ada error saat menampilkan aplikasi. Muat ulang halaman; jika tetap terjadi, kirim pesan error ini.</p>
            <pre>{this.state.error.message}</pre>
            <button className="primary" onClick={() => window.location.reload()}>Muat ulang</button>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}

void i18n.use(initReactI18next).init({
  resources: { id: { translation: id }, en: { translation: en } },
  lng: readLanguage(),
  fallbackLng: 'id',
  interpolation: { escapeValue: false },
});

const root = document.getElementById('root');
if (root) {
  createRoot(root).render(
    <React.StrictMode>
      <AppErrorBoundary><App /></AppErrorBoundary>
    </React.StrictMode>,
  );
}
