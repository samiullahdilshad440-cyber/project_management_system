import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import api, { apiUrl, errMsg } from '../api';
import DateTimePicker from '../components/DateTimePicker';
import Line from '../components/Line';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { fileSize, fullDate } from '../lib/format';
import { useBars, useHeadingReveal, useReveal } from '../lib/gsap';

const FILTERS = [['all', 'All'], ['pending', 'Awaiting review'], ['approved', 'Approved'], ['changes_requested', 'Changes'], ['rejected', 'Rejected']];
const TYPES = ['pdf', 'docx', 'doc', 'pptx', 'zip', 'png', 'jpg'];
const emptySection = { title: '', description: '', deadline: '', allowed_types: ['pdf', 'docx'] };

function SectionForm({ onCreated }) {
  const [form, setForm] = useState(emptySection);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const toggle = (t) => setForm({
    ...form,
    allowed_types: form.allowed_types.includes(t) ? form.allowed_types.filter((x) => x !== t) : [...form.allowed_types, t],
  });

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const body = { ...form, deadline: form.deadline ? new Date(form.deadline).toISOString() : null };
      onCreated((await api.post('/sections', body)).data);
      setForm(emptySection);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="card grid gap-3 hover:!border-line sm:grid-cols-2">
      <input className="input" placeholder="Section title, e.g. Proposal report" value={form.title} onChange={set('title')} required />
      <DateTimePicker value={form.deadline} onChange={(deadline) => setForm((f) => ({ ...f, deadline }))} />
      <textarea className="input sm:col-span-2" rows={2} placeholder="Instructions for students (optional)" value={form.description} onChange={set('description')} />
      <div className="flex flex-wrap items-center gap-2 sm:col-span-2">
        <span className="label mr-1">Accept</span>
        {TYPES.map((t) => (
          <button type="button" key={t} onClick={() => toggle(t)}
            className={`chip cursor-pointer ${form.allowed_types.includes(t) ? 'border-lime text-lime' : 'text-neutral-500'}`}>.{t}</button>
        ))}
      </div>
      {error && <p className="text-sm text-red-400 sm:col-span-2">{error}</p>}
      <div><button className="btn" disabled={busy || !form.allowed_types.length}>{busy ? 'Opening…' : 'Open upload section'}</button></div>
    </form>
  );
}

function SectionRow({ section, onDelete }) {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState(null);

  const toggle = async () => {
    setOpen(!open);
    if (!open) setRows((await api.get(`/sections/${section.id}/submissions`)).data.rows);
  };
  const remove = async () => {
    if (!window.confirm(`Delete “${section.title}” and every file uploaded to it?`)) return;
    await api.delete(`/sections/${section.id}`);
    onDelete(section.id);
  };
  const pct = section.groups ? Math.round((section.submitted / section.groups) * 100) : 0;

  return (
    <div data-card className="card hover:!border-line">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="display text-3xl">{section.title}</h3>
          <p className="label mt-1">
            {section.deadline ? `Due ${fullDate(section.deadline)}` : 'No deadline'} · {section.allowed_types.join(' · ')}
          </p>
        </div>
        <div className="flex gap-2">
          <button className="btn-ghost" onClick={toggle}>{open ? 'Hide' : 'Submissions'}</button>
          <button className="btn-ghost hover:!border-red-400 hover:!text-red-400" onClick={remove}>Delete</button>
        </div>
      </div>
      {section.description && <p className="mt-2 text-sm text-neutral-400">{section.description}</p>}
      <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-line" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div data-bar className="h-full origin-left bg-lime" style={{ width: `${pct}%` }} />
      </div>
      <p className="label mt-2">{section.submitted}/{section.groups} groups submitted</p>

      {open && (
        <ul className="mt-4 divide-y divide-line border-t border-line">
          {!rows && <li className="label py-3">Loading…</li>}
          {rows?.map((r) => (
            <li key={r.project_id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
              <Link to={`/projects/${r.project_id}`} className="font-semibold hover:text-lime">
                {r.title} <span className="font-normal text-neutral-500">· {r.leader.name}</span>
              </Link>
              {r.submission ? (
                <a href={apiUrl(`/submissions/${r.submission.id}/download`)} className="label hover:!text-lime">
                  {r.submission.late && <span className="text-orange-400">Late · </span>}
                  {r.submission.filename} · {fileSize(r.submission.size)} ↓
                </a>
              ) : <span className="label">Not submitted</span>}
            </li>
          ))}
          {rows && !rows.length && <li className="label py-3">No groups yet.</li>}
        </ul>
      )}
    </div>
  );
}

export default function TeacherDashboard() {
  const { user } = useAuth();
  const { subscribe } = useRealtime();
  const [projects, setProjects] = useState(null);
  const [sections, setSections] = useState([]);
  const [filter, setFilter] = useState('all');
  const root = useRef(null);

  const load = useCallback(() => {
    api.get('/projects').then((r) => setProjects(r.data));
    api.get('/sections').then((r) => setSections(r.data));
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => subscribe((e) => e.type === 'notification' && ['project', 'upload'].includes(e.notification.kind) && load()), [subscribe, load]);

  const shown = (projects || []).filter((p) => filter === 'all' || p.status === filter);
  useHeadingReveal(root);
  useReveal(root, '[data-card]', [shown.length, sections.length]);
  useBars(root, [sections.length]);

  if (!projects) return <main className="mx-auto max-w-6xl px-6 py-10"><p className="label">Loading…</p></main>;

  return (
    <main ref={root} className="mx-auto max-w-6xl px-6 py-10">
      <p className="label">{user.designation} · {user.department}</p>
      <h1 className="display text-7xl sm:text-9xl">
        <Line>My</Line>
        <Line className="text-lime">Groups</Line>
      </h1>

      <nav className="mt-8 flex flex-wrap gap-1">
        {FILTERS.map(([k, label]) => {
          const n = k === 'all' ? projects.length : projects.filter((p) => p.status === k).length;
          return (
            <button key={k} className={`tab border border-line ${filter === k ? 'tab-on !border-lime' : ''}`} onClick={() => setFilter(k)}>
              {label} {n}
            </button>
          );
        })}
      </nav>

      <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((p) => (
          <Link key={p.id} to={`/projects/${p.id}`} data-card className="card flex flex-col">
            <div className="flex items-center justify-between gap-2">
              <span className="label text-lime">{p.my_role === 'supervisor' ? 'Supervisor' : 'Co-supervisor'}</span>
              <StatusBadge status={p.status} />
            </div>
            <h2 className="display mt-3 text-3xl">{p.title}</h2>
            <p className="mt-2 line-clamp-2 flex-1 text-sm text-neutral-400">{p.description}</p>
            <div className="label mt-4 flex justify-between">
              <span>{p.leader.name} +{p.members.length}</span>
              <span>{p.leader.reg_no}</span>
            </div>
          </Link>
        ))}
        {!shown.length && (
          <p className="label col-span-full py-10 text-center">
            {projects.length ? 'Nothing in this filter.' : 'No groups have picked you yet. They will show up here the moment they do.'}
          </p>
        )}
      </div>

      <section className="mt-16">
        <h2 className="display text-5xl sm:text-6xl">Upload <span className="text-lime">Sections</span></h2>
        <p className="label mt-2">Every group you supervise or co-supervise can upload one file per section.</p>
        <div className="mt-6 space-y-4">
          <SectionForm onCreated={(s) => setSections([{ ...s, groups: projects.length }, ...sections])} />
          {sections.map((s) => (
            <SectionRow key={s.id} section={s} onDelete={(id) => setSections(sections.filter((x) => x.id !== id))} />
          ))}
        </div>
      </section>
    </main>
  );
}
