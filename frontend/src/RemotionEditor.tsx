import React, { useEffect, useMemo, useState } from 'react';
import { Player } from '@remotion/player';
import { ClipComposition, ClipProps } from './remotion/ClipComposition';

type Caption = { start: number; end: number; text: string };
type Item = {
  id: string;
  src: string;
  start: number;
  end: number;
  title: string;
  text: string;
  track: string;
  transition?: 'cut' | 'fade' | 'slide';
  fontSize?: number;
  framing?: 'crop' | 'blur' | 'contain';
  visualStyle?: 'natural' | 'warm' | 'cinematic' | 'monochrome';
  captions?: Caption[];
};
type Props = {
  videoUrl: string;
  fileId: string;
  onExport: (item: Item, fps: number) => Promise<void>;
};

export default function RemotionEditor({ videoUrl, fileId, onExport }: Props) {
  const [items, setItems] = useState<Item[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [active, setActive] = useState('');
  const [saving, setSaving] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [fps, setFps] = useState(30);
  const [zoom, setZoom] = useState(3);
  const [instruction, setInstruction] = useState('Buat beberapa Shorts yang menarik, tambahkan hook singkat dan subtitle yang sinkron.');
  const [error, setError] = useState('');
  const current = items.find(item => item.id === active);

  useEffect(() => {
    fetch(`/api/editor/${fileId}`)
      .then(response => {
        if (!response.ok) throw new Error('Timeline API returned an error.');
        return response.json();
      })
      .then(data => {
        setItems(data.items || []);
        setFps(data.fps || 30);
        if (data.items?.length) setActive(data.items[0].id);
        setLoaded(true);
      })
      .catch(() => setError('Timeline gagal dimuat.'));
  }, [fileId]);

  useEffect(() => {
    if (!fileId || !loaded) return;
    const timer = window.setTimeout(() => {
      setSaving(true);
      fetch(`/api/editor/${fileId}`, {
        method: 'PUT',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ fps, items }),
      }).finally(() => setSaving(false));
    }, 500);
    return () => window.clearTimeout(timer);
  }, [items, fps, fileId, loaded]);

  const addClip = () => {
    const item: Item = {
      id: crypto.randomUUID(), src: videoUrl, start: 0, end: 30,
      title: 'New clip', text: '', track: 'video', transition: 'fade', fontSize: 48, framing: 'crop', visualStyle: 'natural', captions: [],
    };
    setItems(previous => [...previous, item]);
    setActive(item.id);
  };

  const update = (key: keyof Item, value: unknown) => {
    if (!current) return;
    setItems(previous => previous.map(item => item.id === current.id ? { ...item, [key]: value } : item));
  };

  const generateEdit = async () => {
    setGenerating(true);
    setError('');
    try {
      const response = await fetch(`/api/editor/${fileId}/ai-edit`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ instruction, count: 3, fps }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || 'AI edit gagal dibuat.');
      setItems(result.items || []);
      setFps(result.fps || fps);
      setActive(result.items?.[0]?.id || '');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'AI edit gagal dibuat.');
    } finally {
      setGenerating(false);
    }
  };

  const composition = useMemo<ClipProps>(() => ({
    src: current?.src || videoUrl,
    startTime: current?.start || 0,
    title: current?.text || current?.title || '',
    captions: current?.captions || [],
    fontSize: current?.fontSize || 48,
    transition: current?.transition || 'fade',
    framing: current?.framing || 'crop',
    visualStyle: current?.visualStyle || 'natural',
    ratio: '9:16',
  }), [current, videoUrl]);

  const timelineDuration = Math.max(30, ...items.map(item => item.end));

  return <div className="remotion-editor">
    <div className="editor-toolbar">
      <button onClick={addClip}>Add clip</button>
      <button disabled={!current} onClick={() => current && onExport(current, fps)}>Export MP4</button>
      <span>{saving ? 'Saving…' : 'Saved'}</span>
      <label>FPS <select value={fps} onChange={event => setFps(Number(event.target.value))}>
        <option>24</option><option>25</option><option>30</option><option>50</option><option>60</option>
      </select></label>
      <label>Zoom <input type="range" min="1" max="8" value={zoom} onChange={event => setZoom(Number(event.target.value))} /></label>
    </div>

    <section className="ai-director">
      <div><b>AI Director · Ollama → Remotion</b><small>AI builds an editable clip, caption, overlay, and transition plan from this video's transcript.</small></div>
      <textarea aria-label="AI edit instructions" value={instruction} onChange={event => setInstruction(event.target.value)} />
      <button className="primary" disabled={!loaded || generating} onClick={generateEdit}>{generating ? 'AI is editing…' : 'AI edit video'}</button>
      {error && <p role="alert">{error}</p>}
    </section>

    <div className="editor-workspace">
      <aside className="editor-assets"><b>Media</b>{videoUrl ? <video src={videoUrl} controls /> : <p>Select a video</p>}<button onClick={addClip}>Add to timeline</button></aside>
      <section className="editor-preview"><b>Preview · Remotion Player</b>
        <Player component={ClipComposition} inputProps={composition} durationInFrames={Math.max(1, Math.round(((current?.end || 30) - (current?.start || 0)) * fps))} compositionWidth={720} compositionHeight={1280} fps={fps} controls style={{ width: 'min(100%,420px)', aspectRatio: '9/16' }} />
      </section>
      <aside className="editor-properties"><b>Properties</b>{current ? <>
        <label>Start (source seconds)<input type="number" min="0" step="0.1" value={current.start} onChange={event => update('start', Number(event.target.value))} /></label>
        <label>End (source seconds)<input type="number" min="0.1" step="0.1" value={current.end} onChange={event => update('end', Number(event.target.value))} /></label>
        <label>Title<input value={current.title} onChange={event => update('title', event.target.value)} /></label>
        <label>Overlay text<input value={current.text} onChange={event => update('text', event.target.value)} /></label>
        <label>Transition<select value={current.transition || 'fade'} onChange={event => update('transition', event.target.value)}><option value="cut">Cut</option><option value="fade">Fade</option><option value="slide">Slide</option></select></label>
        <label>Framing<select value={current.framing || 'crop'} onChange={event => update('framing', event.target.value)}><option value="crop">Vertical crop</option><option value="blur">Blurred fill</option><option value="contain">Contain</option></select></label>
        <label>Visual style<select value={current.visualStyle || 'natural'} onChange={event => update('visualStyle', event.target.value)}><option value="natural">Natural</option><option value="warm">Warm</option><option value="cinematic">Cinematic</option><option value="monochrome">Monochrome</option></select></label>
        <label>Text size<input type="number" min="24" max="96" value={current.fontSize || 48} onChange={event => update('fontSize', Number(event.target.value))} /></label>
        <button onClick={() => { setItems(previous => previous.filter(item => item.id !== current.id)); setActive(''); }}>Delete clip</button>
      </> : <p>Select a timeline item</p>}</aside>
    </div>

    <div className="timeline"><div className="timeline-head">Timeline · {fps} FPS · {timelineDuration.toFixed(1)}s</div>
      {['video', 'audio', 'subtitles', 'overlays'].map(track => <div className="track" key={track}><b>{track}</b><div className="track-lane">
        {items.filter(item => item.track === track || track === 'video' && item.track === 'video').map(item => <button key={item.id} className={'timeline-clip ' + (active === item.id ? 'active' : '')} style={{ left: item.start * zoom, width: Math.max(70, (item.end - item.start) * zoom) }} onClick={() => setActive(item.id)}>{item.title}</button>)}
      </div></div>)}
    </div>
  </div>;
}
