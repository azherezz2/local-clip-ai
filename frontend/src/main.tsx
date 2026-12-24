import React from 'react';
import { createRoot } from 'react-dom/client';
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import id from './locales/id/translation.json';
import en from './locales/en/translation.json';
import App from './App';
import './style.css';

type ErrorProps = { error: Error; retry: () => void };

function StartupError({ error, retry }: ErrorProps) {
  return <main className="startup-error" role="alert">
    <div className="startup-error-card">
      <div className="eyebrow">LOCAL CLIPPER</div>
      <h1>Frontend gagal dimuat</h1>
      <p>Aplikasi gagal memulai. Muat ulang halaman untuk mencoba lagi.</p>
      <pre>{error.message}</pre>
      <button className="primary" onClick={retry}>Muat ulang</button>
    </div>
  </main>;
}

class AppErrorBoundary extends React.Component<React.PropsWithChildren, { error: Error | null }> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error('Frontend render failed', error);
  }

  render() {
    return this.state.error
      ? <StartupError error={this.state.error} retry={() => window.location.reload()} />
      : this.props.children;
  }
}

const rootElement = document.getElementById('root');
if (!rootElement) {
  document.body.textContent = 'LOCAL-CLIPPER could not find its application root.';
  throw new Error('Missing #root element');
}

const root = createRoot(rootElement);
function showStartupError(cause: unknown) {
  const error = cause instanceof Error ? cause : new Error(String(cause));
  console.error('Frontend startup failed', error);
  root.render(<StartupError error={error} retry={() => window.location.reload()} />);
}

async function startApp() {
  try {
    let language = 'id';
    try { language = localStorage.getItem('lc-lang') || 'id'; } catch { /* Storage can be disabled. */ }

    await i18n.use(initReactI18next).init({
      resources: { id: { translation: id }, en: { translation: en } },
      lng: language,
      fallbackLng: 'id',
      interpolation: { escapeValue: false },
      initImmediate: false,
    });

    root.render(<React.StrictMode><AppErrorBoundary><App /></AppErrorBoundary></React.StrictMode>);
  } catch (error) {
    showStartupError(error);
  }
}

void startApp();
