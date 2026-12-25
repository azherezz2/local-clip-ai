import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Check, Cpu, RefreshCw, Server } from 'lucide-react';

type Model = { id: string; name: string; provider?: string; providers?: string[] };
type ProviderInfo = { available?: boolean; configured?: boolean; connection_verified?: boolean; selected?: boolean; note?: string; runtime_url?: string };
type Props = { models: Model[]; selectedModel: string; onSelectModel: (id: string) => void };

export default function ProviderSettings({ models, selectedModel, onSelectModel }: Props) {
  const { t } = useTranslation();
  const [config, setConfig] = useState<any>(null);
  const [providers, setProviders] = useState<Record<string, ProviderInfo>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const model = models.find(item => item.id === selectedModel);

  async function refresh() {
    setError('');
    try {
      const response = await fetch('/api/config');
      if (!response.ok) throw new Error(`Request failed (${response.status})`);
      const data = await response.json();
      setConfig(data); setProviders(data.providers || {});
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }
  useEffect(() => { void refresh(); }, []);

  async function selectProvider(provider: string) {
    if (!model) return;
    setBusy(true); setError(''); setMessage('');
    try {
      const response = await fetch(`/api/models/${model.id}/select?provider=${encodeURIComponent(provider)}`, { method: 'POST' });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
      setMessage(t('providerSaved'));
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  return <div className="provider-page">
    <section className="panel">
      <div className="section-title"><h2><Cpu size={19}/>{t('providerSettingsTitle')}</h2><button className="text-button" onClick={() => void refresh()}><RefreshCw size={15}/>{t('refresh')}</button></div>
      {error && <div className="notice" role="alert">{error}</div>}
      <label htmlFor="provider-model">{t('providerModel')}</label>
      <select id="provider-model" value={selectedModel} onChange={e => onSelectModel(e.target.value)}><option value="">{t('providerChooseModel')}</option>{models.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
      {model && <><label htmlFor="provider-choice">{t('providerForModel')}</label><select id="provider-choice" value={model.provider || ''} disabled={busy || !model.providers?.length} onChange={e => void selectProvider(e.target.value)}><option value="">{t('providerChoose')}</option>{model.providers?.map(provider => <option value={provider} key={provider}>{provider}</option>)}</select><p className="muted">{model.providers?.length ? t('providerCompatible') : t('providerNoneCompatible')}</p></>}
      {message && <div className="success-notice" role="status">{message}</div>}
    </section>
    <section className="panel">
      <div className="section-title"><h2><Server size={19}/>{t('providerRuntimeTitle')}</h2><span className={'badge '+(config ? '':'dim')}>{config ? t('connected') : t('unavailable')}</span></div>
      {config ? <><div className="config-grid"><div><small>{t('providerDefault')}</small><b>{config.provider || '—'}</b></div><div><small>{t('providerModelName')}</small><b>{config.model || t('notConfigured')}</b></div><div><small>{t('providerDevice')}</small><b>{config.device || '—'}</b></div><div><small>FFmpeg</small><b>{config.ffmpeg_available ? t('available') : t('unavailable')}</b></div></div>
        <div className="provider-list">{Object.entries(providers).map(([name, info]) => { const verified=info.connection_verified ?? info.available; const configured=info.configured ?? info.available; return <div className="provider-row" key={name}><span className={'provider-state '+(verified ? 'ready' : '')}>{verified ? <Check size={14}/> : <span>!</span>}</span><div><b>{name.split('_').join(' ')}</b><small>{info.note || ''}{info.runtime_url ? ` · ${info.runtime_url}` : ''}</small></div><span className={'badge '+(verified ? '' : 'dim')}>{verified ? t('available') : configured ? t('configured') : t('unavailable')}</span></div>; })}</div>
      </> : <div className="empty">{t('providerNoConfig')}</div>}
    </section>
  </div>;
}
