import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Download, ExternalLink, Search, Youtube } from 'lucide-react';

type Metadata = { id: string; title?: string; channel?: string; duration?: number; thumbnail?: string; webpage_url?: string };
type Props = { onDownloaded: (videoId: string) => void };

async function request<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data as T;
}

export default function YouTubeDownloader({ onDownloaded }: Props) {
  const { t } = useTranslation();
  const [url, setUrl] = useState('');
  const [metadata, setMetadata] = useState<Metadata | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  async function preview() {
    setBusy(true); setError(''); setDone(false); setMetadata(null);
    try { setMetadata(await request<Metadata>('/api/youtube/metadata', { url: url.trim() })); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  async function download() {
    setBusy(true); setError('');
    try {
      const result = await request<{ video_id: string }>('/api/youtube/download', { url: url.trim() });
      setDone(true); onDownloaded(result.video_id);
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  return <div className="panel feature-panel">
    <div className="section-title"><h2><Youtube size={19}/>{t('youtubeTitle')}</h2></div>
    <label htmlFor="youtube-url">{t('youtubeUrl')}</label>
    <div className="youtube-input"><input id="youtube-url" type="url" value={url} onChange={e => { setUrl(e.target.value); setDone(false); }} placeholder="https://www.youtube.com/watch?v=…" />
      <button className="text-button" disabled={busy || !url.trim()} onClick={preview}><Search size={16}/>{t('preview')}</button></div>
    <p className="muted">{t('youtubeSupported')}</p>
    {error && <div className="notice" role="alert">{error}</div>}
    {metadata && <div className="youtube-preview">
      {metadata.thumbnail && <img src={metadata.thumbnail} alt="" />}
      <div className="youtube-meta"><b>{metadata.title || metadata.id}</b><span>{metadata.channel || t('unknownChannel')}</span><span>{metadata.duration == null ? '' : `${Math.floor(metadata.duration / 60)}:${String(metadata.duration % 60).padStart(2, '0')}`}</span>
        {metadata.webpage_url && <a href={metadata.webpage_url} target="_blank" rel="noreferrer"><ExternalLink size={14}/>{t('openVideo')}</a>}</div>
      <button className="primary" disabled={busy} onClick={download}><Download size={16}/>{busy ? t('downloading') : t('downloadVideo')}</button>
    </div>}
    {busy && <div className="inline-status" aria-live="polite">{metadata ? t('downloading') : t('loadingMetadata')}</div>}
    {done && <div className="success-notice">{t('youtubeAdded')}</div>}
  </div>;
}
