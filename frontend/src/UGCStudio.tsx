import { useState } from 'react';
import { Clapperboard, Copy, Sparkles } from 'lucide-react';

type FileInfo = { id: string; name: string; duration: number | null };
type Scene = { id: string; start: number; end: number; narration: string; overlay_text: string; visual_direction: string };
type Draft = { hook: string; script: string; cta: string; scenes: Scene[]; video_id?: string; source: string };

async function streamRequest(url: string, body: unknown, onToken: (text: string) => void): Promise<Draft> {
  const response = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  if (!response.ok) {
    const text = await response.text();
    let message = `Request failed (${response.status})`;
    try { message = JSON.parse(text).detail || message; } catch { /* gateway may return an HTML timeout page */ }
    throw new Error(message);
  }
  if (!response.body) throw new Error('Streaming response is unavailable in this browser.');
  const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = ''; let result: Draft | undefined; let streamError = '';
  const consume = (line: string) => {
    if (!line.trim()) return;
    const event = JSON.parse(line);
    if (event.type === 'token') onToken(String(event.text || ''));
    if (event.type === 'result') result = event.data as Draft;
    if (event.type === 'error') streamError = String(event.message || 'UGC generation failed.');
  };
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const lines = buffer.split('\n'); buffer = lines.pop() || '';
    for (const line of lines) consume(line);
    if (done) break;
  }
  if (buffer.trim()) consume(buffer);
  if (streamError) throw new Error(streamError);
  if (!result) throw new Error('Ollama stream ended before a validated UGC script arrived.');
  return result;
}

export default function UGCStudio({ files, onEdit }: { files: FileInfo[]; onEdit: (videoId: string) => void }) {
  const [product, setProduct] = useState('');
  const [audience, setAudience] = useState('');
  const [tone, setTone] = useState('friendly and energetic');
  const [duration, setDuration] = useState(30);
  const [videoId, setVideoId] = useState('');
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [streamedChars, setStreamedChars] = useState(0);

  async function generate() {
    setBusy(true); setError(''); setDraft(null); setStreamedChars(0);
    try { setDraft(await streamRequest('/api/ugc/generate', { product, audience, tone, duration_seconds: duration, video_id: videoId || null, stream: true }, chunk => setStreamedChars(count => count + chunk.length))); }
    catch (cause) { setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { setBusy(false); }
  }

  async function applyTimeline() {
    if (!draft?.video_id) return;
    setBusy(true); setError('');
    try {
      const items = draft.scenes.map(scene => ({ id: scene.id, src: `/api/files/${draft.video_id}/stream`, start: scene.start, end: scene.end, title: scene.overlay_text || 'UGC scene', text: scene.overlay_text, narration: scene.narration, visualDirection: scene.visual_direction, track: 'video', transition: 'fade', fontSize: 48, framing: 'crop', visualStyle: 'natural', captions: [] }));
      const response = await fetch(`/api/editor/${draft.video_id}`, { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ fps: 30, items }) });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail || 'Could not apply UGC scenes to the editor.');
      onEdit(draft.video_id);
    } catch (cause) { setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { setBusy(false); }
  }

  async function copyScript() {
    if (!draft) return;
    try { await navigator.clipboard.writeText(draft.script); }
    catch { setError('Clipboard access was blocked. Select the script and copy it manually.'); }
  }

  return <div className="ugc-layout">
    <section className="panel ugc-brief">
      <div className="section-title"><h2><Clapperboard size={19}/> AI UGC Creator</h2><span className="studio-local">Ollama · local</span></div>
      <p className="muted">Turn a product brief into a short, truthful creator script and scene plan. Use a local video to create an editable Remotion draft.</p>
      <label htmlFor="ugc-product">Product facts and brief</label>
      <textarea id="ugc-product" value={product} maxLength={2000} onChange={event => setProduct(event.target.value)} placeholder="Describe the product and facts the video may claim…" />
      <div className="ugc-fields"><div><label htmlFor="ugc-audience">Audience</label><input id="ugc-audience" value={audience} maxLength={300} onChange={event => setAudience(event.target.value)} placeholder="Who is this for?" /></div><div><label htmlFor="ugc-tone">Tone</label><input id="ugc-tone" value={tone} maxLength={80} onChange={event => setTone(event.target.value)} /></div></div>
      <div className="ugc-fields"><div><label htmlFor="ugc-duration">Length</label><select id="ugc-duration" value={duration} onChange={event => setDuration(Number(event.target.value))}>{[15, 20, 30, 45, 60].map(value => <option value={value} key={value}>{value} seconds</option>)}</select></div><div><label htmlFor="ugc-video">Local video for editable draft</label><select id="ugc-video" value={videoId} onChange={event => setVideoId(event.target.value)}><option value="">Script only</option>{files.map(file => <option key={file.id} value={file.id}>{file.name}</option>)}</select></div></div>
      <button className="primary studio-generate" disabled={!product.trim() || busy} onClick={generate}><Sparkles size={16}/>{busy ? 'Writing UGC concept…' : 'Generate script and scenes'}</button>
      {busy && <p className="muted" role="status">Receiving Ollama stream · {streamedChars} characters</p>}
      {error && <div role="alert" className="notice">{error}</div>}
    </section>
    {draft && <section className="ugc-output">
      <article className="panel ugc-hook"><small>OPENING HOOK</small><h2>{draft.hook || 'UGC concept'}</h2><p>{draft.cta}</p></article>
      <article className="panel ugc-script"><div className="section-title"><h2>Creator script</h2><button className="icon-action" onClick={copyScript} aria-label="Copy creator script"><Copy size={15}/></button></div><p>{draft.script}</p></article>
      <article className="panel"><div className="section-title"><h2>Scene plan</h2>{draft.video_id && <button className="primary" disabled={busy} onClick={applyTimeline}>Open editable timeline</button>}</div><div className="ugc-scenes">{draft.scenes.map((scene, index) => <div className="ugc-scene" key={scene.id}><b>{String(index + 1).padStart(2, '0')} · {scene.start.toFixed(1)}–{scene.end.toFixed(1)}s</b><strong>{scene.overlay_text || 'Scene overlay'}</strong><p>{scene.narration}</p><small>{scene.visual_direction}</small></div>)}</div>{!draft.video_id && <p className="muted">Select a local video before generating to send these scenes into the Remotion editor.</p>}</article>
    </section>}
  </div>;
}
