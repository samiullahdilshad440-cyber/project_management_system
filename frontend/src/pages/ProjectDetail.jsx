import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import api, { errMsg } from '../api';
import ProjectWorkspace from '../components/ProjectWorkspace';

function ProjectLoader({ id }) {
  const [project, setProject] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get(`/projects/${id}`).then((r) => setProject(r.data)).catch((e) => setError(errMsg(e, 'Project not found')));
  }, [id]);

  if (error) return <p className="text-red-400">{error}</p>;
  if (!project) return <p className="label">Loading…</p>;
  return <ProjectWorkspace project={project} onChange={(p) => setProject({ ...project, ...p })} />;
}

export default function ProjectDetail() {
  const { id } = useParams();
  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <Link to="/dashboard" className="label hover:text-lime">← Dashboard</Link>
      <div className="mt-4"><ProjectLoader key={id} id={id} /></div>
    </main>
  );
}
