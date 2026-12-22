import { useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import api, { errMsg } from '../api';
import { useAuth } from '../context/AuthContext';
import Avatar from './Avatar';
import Chat from './Chat';
import Line from './Line';
import SectionFiles from './SectionFiles';
import StatusBadge from './StatusBadge';
import { useHeadingReveal } from '../lib/gsap';

const TABS = [['overview', 'Overview'], ['chat', 'Chat'], ['files', 'Reports']];

function Person({ label, person, online }) {
  if (!person) return null;
  return (
    <div className="flex items-center gap-3">
      <Avatar person={person} online={online} />
      <div className="min-w-0">
        <p className="label !text-[10px]">{label}</p>
        <p className="truncate font-semibold">{person.name}</p>
        <p className="truncate text-xs text-neutral-500">{person.designation || person.email}</p>
      </div>
    </div>
  );
}

function ReviewBox({ project, onChange }) {
  const [feedback, setFeedback] = useState(project.feedback || '');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  const review = async (status) => {
    setBusy(status);
    setError('');
    try {
      onChange((await api.post(`/projects/${project.id}/review`, { status, feedback })).data);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="card hover:!border-line">
      <h3 className="display text-2xl">Review proposal</h3>
      <textarea className="input mt-3" rows={3} placeholder="Feedback for the group (optional)"
        value={feedback} onChange={(e) => setFeedback(e.target.value)} />
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="btn" disabled={!!busy} onClick={() => review('approved')}>{busy === 'approved' ? '…' : 'Approve'}</button>
        <button className="btn-ghost" disabled={!!busy} onClick={() => review('changes_requested')}>Request changes</button>
        <button className="btn-ghost hover:!border-red-400 hover:!text-red-400" disabled={!!busy} onClick={() => review('rejected')}>Reject</button>
      </div>
      {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
    </div>
  );
}

export default function ProjectWorkspace({ project, onChange, actions }) {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([k]) => k === params.get('tab')) ? params.get('tab') : 'overview';
  const root = useRef(null);
  useHeadingReveal(root, [project.id]);

  const team = [{ ...project.leader, leader: true }, ...project.members];
  const online = project.online || {};
  const isSupervisor = user.role === 'teacher' && project.supervisor?.id === user.id;

  return (
    <div ref={root}>
      <div className="flex flex-wrap items-center gap-3">
        <span className="label">{project.department}</span>
        <StatusBadge status={project.status} />
      </div>
      <h1 className="display mt-3 text-5xl sm:text-7xl">
        <Line>{project.title}</Line>
      </h1>

      <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
        <nav className="flex gap-1 rounded-full border border-line p-1">
          {TABS.map(([key, label]) => (
            <button key={key} className={`tab ${tab === key ? 'tab-on' : ''}`}
              onClick={() => setParams(key === 'overview' ? {} : { tab: key }, { replace: true })}>
              {label}
            </button>
          ))}
        </nav>
        {actions}
      </div>

      {tab === 'overview' && (
        <div className="mt-8 grid gap-5 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            {project.feedback && (
              <div className="card !border-lime/40">
                <p className="label text-lime">Supervisor feedback</p>
                <p className="mt-2 whitespace-pre-wrap text-sm">{project.feedback}</p>
              </div>
            )}
            <div className="card hover:!border-line">
              <p className="label">Description</p>
              <p className="mt-2 whitespace-pre-wrap text-neutral-300">{project.description}</p>
            </div>
            <div className="card hover:!border-line">
              <p className="label">Team · {team.length} {team.length === 1 ? 'student' : 'students'}</p>
              <table className="mt-3 w-full text-sm">
                <thead>
                  <tr className="label text-left"><th className="pb-2 font-normal">Name</th><th className="pb-2 font-normal">Registration no.</th><th /></tr>
                </thead>
                <tbody>
                  {team.map((m) => (
                    <tr key={m.reg_no} className="border-t border-line">
                      <td className="py-2.5 font-semibold">{m.name}</td>
                      <td className="py-2.5 font-mono text-neutral-400">{m.reg_no}</td>
                      <td className="py-2.5 text-right">{m.leader && <span className="chip border-lime/50 text-lime">Leader</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="space-y-5">
            <div className="card space-y-4 hover:!border-line">
              <Person label="Supervisor" person={project.supervisor} online={online[project.supervisor?.id]} />
              <Person label="Co-supervisor" person={project.co_supervisor} online={online[project.co_supervisor?.id]} />
              <Person label="Group leader" person={project.student} online={online[project.student?.id]} />
            </div>
            {isSupervisor && <ReviewBox project={project} onChange={onChange} />}
          </div>
        </div>
      )}

      {tab === 'chat' && <div className="mt-8"><Chat projectId={project.id} /></div>}
      {tab === 'files' && <div className="mt-8"><SectionFiles projectId={project.id} canUpload={user.role === 'student'} /></div>}
    </div>
  );
}
