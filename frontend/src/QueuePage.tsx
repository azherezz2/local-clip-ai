import { useState } from 'react';
import { Clock3, Download, ListTree, RefreshCw } from 'lucide-react';

type FileInfo = { id: string; name: string; duration: number | null };
type Job = { id: string; kind: string; status: string; progress: number; error?: string; scheduled_at?: string };
type Log = { created_at: string; level: string; message: string };

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data as T;
}

export default function QueuePage({ jobs, files, onRefresh }: { jobs: Job[]; files: FileInfo[]; onRefresh: () => void }) {
  const [videoId, setVideoId] = useState('');
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(30);
  const [when, setWhen] = useState('');
  const [expanded, setExpanded] = useState('');
  const [logs, setLogs] = useState<Record<string, Log[]>>({});
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function schedule() {
    if (!videoId || !when) return;
    setBusy(true); setError('');
    try {
      await api('/api/render/schedule', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ scheduled_at: new Date(when).toISOString(), render: { video_id: videoId, start_time: start, end_time: end, title: 'Scheduled Short', ratio: '9:16', fps: 30, framing: 'crop', visual_style: 'natural' } }) });
      onRefresh();
    } catch (cause) { setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { setBusy(false); }
  }

  async function showLogs(jobId: string) {
    if (expanded === jobId) { setExpanded(''); return; }
    setExpanded(jobId);
    try { const response = await api<{ logs: Log[] }>(`/api/jobs/${jobId}/logs`); setLogs(previous => ({ ...previous, [jobId]: response.logs })); }
    catch (cause) { setError(cause instanceof Error ? cause.message : String(cause)); }
  }

  return <div className="queue-page">
    <section className="panel schedule-panel">
      <div className="section-title"><h2><Clock3 size={19}/> Schedule a render</h2></div>
      <p className="muted">The local scheduler starts rendering at the selected time while the app is running.</p>
      <div className="schedule-fields">
        <label>Video<select value={videoId} onChange={event => { setVideoId(event.target.value); setEnd(files.find(file => file.id === event.target.value)?.duration || 30); }}><option value="">Choose a local video</option>{files.map(file => <option key={file.id} value={file.id}>{file.name}</option>)}</select></label>
        <label>Start (s)<input type="number" min="0" step="0.1" value={start} onChange={event => setStart(Number(event.target.value))}/></label>
        <label>End (s)<input type="number" min="0.1" step="0.1" value={end} onChange={event => setEnd(Number(event.target.value))}/></label>
        <label>Start at<input type="datetime-local" value={when} onChange={event => setWhen(event.target.value)}/></label>
        <button className="primary" disabled={!videoId || !when || busy} onClick={schedule}>{busy ? 'Scheduling…' : 'Schedule render'}</button>
      </div>
      {error && <div className="notice" role="alert">{error}</div>}
    </section>
    <section className="panel jobs-panel">
      <div className="section-title"><h2>Processing jobs</h2><button className="icon-action" onClick={onRefresh} aria-label="Refresh jobs"><RefreshCw size={15}/></button></div>
      {jobs.length ? jobs.map(job => <article className="queue-job" key={job.id}>
        <div className="queue-job-main"><div><b>{job.kind}</b><small>{job.id}</small></div><span className={`queue-state state-${job.status}`}>{job.status}</span><strong>{job.progress}%</strong>{job.status === 'complete' && job.kind === 'render' && <a href={`/api/jobs/${job.id}/download`} aria-label="Download rendered video"><Download size={16}/></a>}<button className="icon-action" aria-label="Show processing log" onClick={() => showLogs(job.id)}><ListTree size={15}/></button></div>
        {job.status === 'scheduled' && job.scheduled_at && <small className="scheduled-at">Starts {new Date(job.scheduled_at).toLocaleString()}</small>}
        {job.error && <p className="job-error">{job.error}</p>}
        {expanded === job.id && <div className="job-log">{(logs[job.id] || []).length ? logs[job.id].map((log, index) => <div key={`${log.created_at}-${index}`} className={log.level === 'error' ? 'log-error' : ''}><time>{new Date(log.created_at + 'Z').toLocaleTimeString()}</time><span>{log.message}</span></div>) : <span>No processing events recorded yet.</span>}</div>}
      </article>) : <div className="empty">No processing jobs yet.</div>}
    </section>
  </div>;
}
