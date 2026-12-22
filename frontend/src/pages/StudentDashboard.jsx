import { useCallback, useEffect, useRef, useState } from 'react';
import api from '../api';
import Line from '../components/Line';
import ProjectForm from '../components/ProjectForm';
import ProjectWorkspace from '../components/ProjectWorkspace';
import { useRealtime } from '../context/RealtimeContext';
import { useHeadingReveal } from '../lib/gsap';

export default function StudentDashboard() {
  const [project, setProject] = useState(undefined);
  const [editing, setEditing] = useState(false);
  const { subscribe } = useRealtime();
  const root = useRef(null);

  const load = useCallback(() => api.get('/projects/mine').then((r) => setProject(r.data)), []);
  useEffect(() => { load(); }, [load]);
  // Supervisor approved / asked for changes: show it straight away.
  useEffect(() => subscribe((e) => e.type === 'notification' && e.notification.kind === 'review' && load()), [subscribe, load]);
  useHeadingReveal(root, [project === null || editing]);

  if (project === undefined) return <main className="mx-auto max-w-6xl px-6 py-10"><p className="label">Loading…</p></main>;

  if (!project || editing) {
    return (
      <main ref={root} className="mx-auto max-w-6xl px-6 py-10">
        <p className="label">{editing ? 'Update and resubmit' : 'Step one'}</p>
        <h1 className="display text-7xl sm:text-9xl">
          <Line>Register</Line>
          <Line className="text-lime">Your FYP</Line>
        </h1>
        <ProjectForm
          initial={editing ? project : null}
          onSaved={(p) => { setProject(p); setEditing(false); }}
          onCancel={editing ? () => setEditing(false) : undefined}
        />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <ProjectWorkspace
        project={project}
        onChange={setProject}
        actions={project.status !== 'approved' && (
          <button className="btn-ghost" onClick={() => setEditing(true)}>Edit project</button>
        )}
      />
    </main>
  );
}
