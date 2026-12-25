import { useMemo, useRef, useState } from 'react';
import { Copy, Download, Sparkles, Youtube } from 'lucide-react';

type FileInfo = { id: string; name: string; duration: number | null };
type Metadata = { titles: string[]; description: string; tags: string[]; chapters: { time: number; title: string }[]; source: string };

async function api<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data as T;
}

export default function YouTubeStudio({ files }: { files: FileInfo[] }) {
  const [videoId, setVideoId] = useState('');
  const [metadata, setMetadata] = useState<Metadata | null>(null);
  const [selectedTitle, setSelectedTitle] = useState(0);
  const [instruction, setInstruction] = useState('Create a clear, clickable YouTube package for this video.');
  const [frame, setFrame] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const video = useRef<HTMLVideoElement>(null);
  const current = files.find(item => item.id === videoId);
  const duration = current?.duration || 0;
  const title = metadata?.titles[selectedTitle] || current?.name || 'Video title';
  const chapterText = useMemo(() => (metadata?.chapters || []).map(item => `${Math.floor(item.time / 60)}:${String(Math.floor(item.time % 60)).padStart(2, '0')} ${item.title}`).join('\n'), [metadata]);

  async function generate() {
    if (!videoId) return;
    setBusy(true); setError('');
    try { setMetadata(await api<Metadata>('/api/studio/generate', { video_id: videoId, instruction })); setSelectedTitle(0); }
    catch (cause) { setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { setBusy(false); }
  }

  async function copy(value: string) {
    try { await navigator.clipboard.writeText(value); }
    catch { setError('Clipboard access was blocked by the browser. Select and copy the text manually.'); }
  }

  function downloadThumbnail() {
    const source = video.current;
    if (!source || !source.videoWidth) { setError('Load the selected video preview before exporting a thumbnail.'); return; }
    const canvas = document.createElement('canvas');
    canvas.width = 1280; canvas.height = 720;
    const context = canvas.getContext('2d');
    if (!context) { setError('Canvas is unavailable in this browser.'); return; }
    const scale = Math.max(canvas.width / source.videoWidth, canvas.height / source.videoHeight);
    const width = source.videoWidth * scale; const height = source.videoHeight * scale;
    context.drawImage(source, (canvas.width - width) / 2, (canvas.height - height) / 2, width, height);
    const shade = context.createLinearGradient(0, 260, 0, 720);
    shade.addColorStop(0, 'rgba(4,8,12,0)'); shade.addColorStop(1, 'rgba(4,8,12,.94)');
    context.fillStyle = shade; context.fillRect(0, 0, 1280, 720);
    const words = title.split(/\s+/); const lines: string[] = []; let line = '';
    context.font = '800 72px Arial';
    for (const word of words) {
      const next = line ? `${line} ${word}` : word;
      if (context.measureText(next).width > 1120 && line) { lines.push(line); line = word; } else line = next;
    }
    if (line) lines.push(line);
    const visibleLines = lines.slice(0, 3); const top = 625 - visibleLines.length * 84;
    context.textAlign = 'center'; context.textBaseline = 'middle'; context.lineWidth = 10;
    visibleLines.forEach((text, index) => {
      const y = top + index * 84;
      context.strokeStyle = 'rgba(0,0,0,.8)'; context.strokeText(text, 640, y, 1120);
      context.fillStyle = '#fff'; context.fillText(text, 640, y, 1120);
    });
    const link = document.createElement('a'); link.download = 'youtube-thumbnail.jpg'; link.href = canvas.toDataURL('image/jpeg', .92); link.click();
  }

  return <div className="studio-grid">
    <section className="panel studio-brief">
      <div className="section-title"><h2><Youtube size={19}/> YouTube Studio</h2><span className="studio-local">Ollama · local</span></div>
      <p className="muted">Build video metadata from the transcript, then design a thumbnail from a frame in your source video.</p>
      <label htmlFor="studio-video">Source video</label>
      <select id="studio-video" value={videoId} onChange={event => { setVideoId(event.target.value); setMetadata(null); }}>
        <option value="">Select a video</option>{files.map(file => <option value={file.id} key={file.id}>{file.name}</option>)}
      </select>
      <label htmlFor="studio-instruction">Direction</label>
      <input id="studio-instruction" value={instruction} maxLength={1000} onChange={event => setInstruction(event.target.value)} />
      <button className="primary studio-generate" disabled={!videoId || busy} onClick={generate}><Sparkles size={16}/>{busy ? 'Generating metadata…' : 'Generate title and description'}</button>
      {error && <div className="notice" role="alert">{error}</div>}
      {metadata && <div className="studio-result">
        <label htmlFor="studio-title">Title ideas</label>
        <select id="studio-title" value={selectedTitle} onChange={event => setSelectedTitle(Number(event.target.value))}>{metadata.titles.map((item, index) => <option value={index} key={`${index}-${item}`}>{item}</option>)}</select>
        <div className="studio-copy-row"><label htmlFor="studio-description">Description</label><button className="icon-action" onClick={() => copy(metadata.description)} aria-label="Copy description"><Copy size={15}/></button></div>
        <textarea id="studio-description" readOnly value={metadata.description}/>
        {chapterText && <><div className="studio-copy-row"><label>Chapters</label><button className="icon-action" onClick={() => copy(chapterText)} aria-label="Copy chapters"><Copy size={15}/></button></div><textarea readOnly value={chapterText}/></>}
        {!!metadata.tags.length && <div className="studio-tags">{metadata.tags.map(tag => <span key={tag}>#{tag}</span>)}</div>}
        <small className="studio-source">Generated from {metadata.source === 'ollama-transcript' ? 'the saved transcript' : 'the source filename'}.</small>
      </div>}
    </section>
    <section className="panel thumbnail-studio">
      <div className="section-title"><h2>Thumbnail composer</h2></div>
      <p className="muted">Choose a clean frame and use the selected title as a readable 16:9 thumbnail.</p>
      {videoId ? <video ref={video} className="studio-video" src={`/api/files/${videoId}/stream`} controls onTimeUpdate={event => setFrame(event.currentTarget.currentTime)} onSeeked={event => setFrame(event.currentTarget.currentTime)}/> : <div className="studio-placeholder">Choose a source video to preview frames.</div>}
      {videoId && <label className="studio-frame">Frame · {frame.toFixed(1)}s<input type="range" min="0" max={Math.max(1, duration)} step="0.1" value={Math.min(frame, duration || frame)} onChange={event => { const next = Number(event.target.value); setFrame(next); if (video.current) video.current.currentTime = next; }}/></label>}
      <div className="thumbnail-title">{title}</div>
      <button className="primary" disabled={!videoId} onClick={downloadThumbnail}><Download size={16}/>Download 1280 × 720 thumbnail</button>
    </section>
  </div>;
}
