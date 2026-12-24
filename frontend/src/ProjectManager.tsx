import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { ArrowUpRight, FolderKanban, Plus, Trash2, X } from 'lucide-react';

type VideoFile = { id: string; name: string; duration: number | null; size_bytes: number };
type Project = { id: string; name: string; created_at: string; files: VideoFile[] };
type Props = { files: VideoFile[]; newVideoId?: string; onOpenEditor: (id: string) => void };

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  const data = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data?.detail || `Request failed (${response.status})`);
  return data as T;
}

export default function ProjectManager({ files, newVideoId, onOpenEditor }: Props) {
  const { t } = useTranslation();
  const [projects, setProjects] = useState<Project[]>([]);
  const [name, setName] = useState('');
  const [initialVideo, setInitialVideo] = useState(newVideoId || '');
  const [addSelections, setAddSelections] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    try { setProjects((await api<{ projects: Project[] }>('/api/projects')).projects || []); setError(''); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => { if (newVideoId) setInitialVideo(newVideoId); }, [newVideoId]);

  async function createProject(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      await api('/api/projects', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name, video_ids: initialVideo ? [initialVideo] : [] }) });
      setName(''); setInitialVideo(''); await refresh();
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  async function mutate(path: string, init: RequestInit) {
    setBusy(true); setError('');
    try { await api(path, init); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  async function rename(project: Project) {
    const next = window.prompt(t('projectRenamePrompt'), project.name)?.trim();
    if (!next || next === project.name) return;
    await mutate(`/api/projects/${project.id}`, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: next }) });
  }

  return <div className="project-page">
    <div className="panel">
      <div className="section-title"><h2><FolderKanban size={19}/>{t('projectsTitle')}</h2><span className="muted">{projects.length} {t('projectsCount')}</span></div>
      <form className="project-create" onSubmit={createProject}>
        <label htmlFor="project-name">{t('projectName')}</label>
        <div className="project-create-row"><input id="project-name" value={name} onChange={e => setName(e.target.value)} required maxLength={120} />
          <select aria-label={t('projectInitialVideo')} value={initialVideo} onChange={e => setInitialVideo(e.target.value)}><option value="">{t('projectNoVideo')}</option>{files.map(f => <option value={f.id} key={f.id}>{f.name}</option>)}</select>
          <button className="primary" disabled={busy || !name.trim()}><Plus size={16}/>{t('projectCreate')}</button></div>
      </form>
      {error && <div className="notice" role="alert">{error}</div>}
    </div>
    {projects.length === 0 ? <div className="empty panel">{t('projectsEmpty')}</div> : <div className="project-list">{projects.map(project => {
      const available = files.filter(file => !project.files.some(existing => existing.id === file.id));
      return <section className="panel project-card" key={project.id}>
        <div className="project-heading"><div><h2>{project.name}</h2><small>{new Date(project.created_at).toLocaleString()}</small></div><div className="project-actions"><button onClick={() => rename(project)} disabled={busy}>{t('projectRename')}</button><button className="danger-button" onClick={() => { if (window.confirm(t('projectDeleteConfirm', { name: project.name }))) void mutate(`/api/projects/${project.id}`, { method: 'DELETE' }); }} disabled={busy}><Trash2 size={15}/>{t('projectDelete')}</button></div></div>
        {project.files.length ? <div className="project-files">{project.files.map(file => <div className="project-file" key={file.id}><div><b>{file.name}</b><small>{file.duration == null ? '—' : `${file.duration.toFixed(1)} s`} · {(file.size_bytes / 1048576).toFixed(1)} MB</small></div><button onClick={() => onOpenEditor(file.id)}><ArrowUpRight size={15}/>{t('projectEditVideo')}</button><button className="icon-button" aria-label={t('projectRemoveVideo', { name: file.name })} onClick={() => void mutate(`/api/projects/${project.id}/files/${file.id}`, { method: 'DELETE' })}><X size={16}/></button></div>)}</div> : <p className="project-empty">{t('projectNoFiles')}</p>}
        {available.length > 0 && <div className="project-add-file"><select aria-label={t('projectAddVideo')} value={addSelections[project.id] || ''} onChange={e => setAddSelections(s => ({ ...s, [project.id]: e.target.value }))}><option value="">{t('projectChooseVideo')}</option>{available.map(file => <option value={file.id} key={file.id}>{file.name}</option>)}</select><button className="text-button" disabled={busy || !addSelections[project.id]} onClick={() => void mutate(`/api/projects/${project.id}/files/${addSelections[project.id]}`, { method: 'POST' })}><Plus size={15}/>{t('projectAddVideo')}</button></div>}
      </section>;
    })}</div>}
  </div>;
}
