import { useEffect, useState } from 'react';
import api, { errMsg } from '../api';
import { useAuth } from '../context/AuthContext';
import Avatar from './Avatar';

const MAX_MEMBERS = 3;
const blankMember = { name: '', reg_no: '' };

function TeacherPicker({ label, list, value, onChange, exclude, optional }) {
  if (!list) return null;
  const options = list.filter((t) => t.id !== exclude);
  return (
    <fieldset className="sm:col-span-2">
      <legend className="label mb-2">{label}{optional && ' (optional)'}</legend>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {optional && (
          <button type="button" onClick={() => onChange('')}
            className={`rounded-xl border px-4 py-3 text-left text-sm transition cursor-pointer ${!value ? 'border-lime bg-lime/10' : 'border-line hover:border-neutral-500'}`}>
            <span className="font-semibold">No co-supervisor</span>
          </button>
        )}
        {options.map((t) => {
          const on = value === t.id;
          const disabled = t.full && !on;
          return (
            <button type="button" key={t.id} disabled={disabled} onClick={() => onChange(t.id)}
              className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-left transition ${
                on ? 'border-lime bg-lime/10' : disabled ? 'cursor-not-allowed border-line opacity-40' : 'cursor-pointer border-line hover:border-neutral-500'}`}>
              <Avatar person={t} />
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">{t.name}</span>
                <span className="label !text-[10px]">{t.designation} · {t.full ? 'Full' : `${t.groups}/${t.max_groups} groups`}</span>
              </span>
            </button>
          );
        })}
        {!options.length && <p className="label">No one available in this department.</p>}
      </div>
    </fieldset>
  );
}

export default function ProjectForm({ initial, onSaved, onCancel }) {
  const { user } = useAuth();
  const [departments, setDepartments] = useState([]);
  const [directoryRaw, setDirectory] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState(() => initial ? {
    leader: initial.leader,
    members: initial.members,
    department: initial.department,
    supervisor_id: initial.supervisor_id,
    co_supervisor_id: initial.co_supervisor_id || '',
    title: initial.title,
    description: initial.description,
  } : {
    leader: { name: user.name, reg_no: '' },
    members: [],
    department: '',
    supervisor_id: '',
    co_supervisor_id: '',
    title: '',
    description: '',
  });

  useEffect(() => { api.get('/departments').then((r) => setDepartments(r.data)); }, []);

  useEffect(() => {
    if (!form.department) return;
    api.get('/teachers', { params: { department: form.department } }).then((r) => setDirectory(r.data));
  }, [form.department]);
  // Only show the list that belongs to the department currently selected.
  const directory = directoryRaw?.department === form.department ? directoryRaw : null;

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const setLeader = (k) => (e) => set('leader', { ...form.leader, [k]: e.target.value });
  const setMember = (i, k) => (e) =>
    set('members', form.members.map((m, j) => (j === i ? { ...m, [k]: e.target.value } : m)));

  const pickDepartment = (e) =>
    setForm((f) => ({ ...f, department: e.target.value, supervisor_id: '', co_supervisor_id: '' }));

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    if (!form.supervisor_id) return setError('Choose a supervisor');
    setBusy(true);
    try {
      const body = { ...form, co_supervisor_id: form.co_supervisor_id || null };
      const { data } = initial ? await api.put('/projects/mine', body) : await api.post('/projects', body);
      onSaved(data);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="card mt-10 grid gap-6 hover:!border-line sm:grid-cols-2">
      <section className="sm:col-span-2">
        <h2 className="display text-3xl">01 <span className="text-lime">Team</span></h2>
        <p className="label mt-1">Group leader (you) plus up to {MAX_MEMBERS} members</p>
        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <input className="input" placeholder="Your name" value={form.leader.name} onChange={setLeader('name')} required />
          <input className="input" placeholder="Registration no. e.g. FA22-BCS-001" value={form.leader.reg_no} onChange={setLeader('reg_no')} required />
          <span className="chip self-center border-lime/50 text-lime">Leader</span>

          {form.members.map((m, i) => (
            <div key={i} className="contents">
              <input className="input" placeholder={`Member ${i + 1} name`} value={m.name} onChange={setMember(i, 'name')} required />
              <input className="input" placeholder="Registration no." value={m.reg_no} onChange={setMember(i, 'reg_no')} required />
              <button type="button" className="btn-ghost" onClick={() => set('members', form.members.filter((_, j) => j !== i))}>Remove</button>
            </div>
          ))}
        </div>
        {form.members.length < MAX_MEMBERS && (
          <button type="button" className="btn-ghost mt-3" onClick={() => set('members', [...form.members, { ...blankMember }])}>
            + Add member
          </button>
        )}
      </section>

      <section className="grid gap-4 sm:col-span-2 sm:grid-cols-2">
        <h2 className="display text-3xl sm:col-span-2">02 <span className="text-lime">Supervision</span></h2>
        <select className="input sm:col-span-2" value={form.department} onChange={pickDepartment} required>
          <option value="">Select department…</option>
          {departments.map((d) => <option key={d} value={d}>{d}</option>)}
        </select>
        {form.department && !directory && <p className="label">Loading teachers…</p>}
        <TeacherPicker label="Supervisor" list={directory?.supervisors} value={form.supervisor_id}
          exclude={form.co_supervisor_id} onChange={(v) => set('supervisor_id', v)} />
        <TeacherPicker label="Co-supervisor" optional list={directory?.co_supervisors} value={form.co_supervisor_id}
          exclude={form.supervisor_id} onChange={(v) => set('co_supervisor_id', v)} />
      </section>

      <section className="grid gap-3 sm:col-span-2">
        <h2 className="display text-3xl">03 <span className="text-lime">Project</span></h2>
        <input className="input" placeholder="Project title" value={form.title} onChange={(e) => set('title', e.target.value)} required minLength={5} maxLength={160} />
        <textarea className="input" rows={5} placeholder="Describe the problem, your approach and the expected outcome (20+ characters)"
          value={form.description} onChange={(e) => set('description', e.target.value)} required minLength={20} maxLength={4000} />
      </section>

      {error && <p className="text-sm text-red-400 sm:col-span-2">{error}</p>}
      <div className="flex gap-2 sm:col-span-2">
        <button className="btn" disabled={busy}>{busy ? 'Saving…' : initial ? 'Resubmit project' : 'Register project'}</button>
        {onCancel && <button type="button" className="btn-ghost" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}
