import { useCallback, useEffect, useRef, useState } from 'react';
import api, { apiUrl, errMsg } from '../api';
import { useRealtime } from '../context/RealtimeContext';
import { fileSize, fullDate } from '../lib/format';
import { useReveal } from '../lib/gsap';

function Deadline({ section }) {
  if (!section.deadline) return <span className="label">No deadline</span>;
  const past = new Date(section.deadline) < new Date();
  return <span className={`label ${past ? '!text-red-400' : ''}`}>Due {fullDate(section.deadline)}</span>;
}

function UploadButton({ section, onDone }) {
  const input = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const upload = async (file) => {
    if (!file) return;
    setBusy(true);
    setError('');
    const body = new FormData();
    body.append('file', file);
    try {
      await api.post(`/sections/${section.id}/submit`, body);
      onDone();
    } catch (err) {
      setError(errMsg(err, 'Upload failed'));
    } finally {
      setBusy(false);
      input.current.value = '';
    }
  };

  return (
    <div>
      <input ref={input} type="file" hidden accept={section.allowed_types.map((t) => `.${t}`).join(',')}
        onChange={(e) => upload(e.target.files[0])} />
      <button className="btn" disabled={busy} onClick={() => input.current.click()}>
        {busy ? 'Uploading…' : section.submission ? 'Replace file' : 'Upload'}
      </button>
      {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
    </div>
  );
}

/** Upload slots opened by the group's supervisors, with this group's file in each. */
export default function SectionFiles({ projectId, canUpload }) {
  const [sections, setSections] = useState(null);
  const { subscribe } = useRealtime();
  const root = useRef(null);

  const load = useCallback(() => {
    api.get(`/projects/${projectId}/sections`).then((r) => setSections(r.data));
  }, [projectId]);

  useEffect(() => { load(); }, [load]);
  // A new slot or a new upload arrives as a notification: refresh the list.
  useEffect(() => subscribe((e) => e.type === 'notification' && e.notification.kind === 'upload' && load()), [subscribe, load]);
  useReveal(root, '[data-card]', [sections?.length]);

  if (!sections) return <p className="label">Loading…</p>;

  return (
    <div ref={root} className="grid gap-4 md:grid-cols-2">
      {sections.map((s) => (
        <div key={s.id} data-card className="card flex flex-col gap-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <span className="label text-lime">{s.teacher_name}</span>
              <h3 className="display mt-1 text-3xl">{s.title}</h3>
            </div>
            {s.submission
              ? <span className={`chip ${s.submission.late ? 'border-orange-400/50 text-orange-400' : 'border-lime/50 text-lime'}`}>{s.submission.late ? 'Late' : 'Submitted'}</span>
              : <span className="chip text-neutral-400">Missing</span>}
          </div>
          {s.description && <p className="text-sm text-neutral-400">{s.description}</p>}
          <div className="flex flex-wrap gap-3"><Deadline section={s} /><span className="label">{s.allowed_types.join(' · ')}</span></div>

          {s.submission && (
            <a href={apiUrl(`/submissions/${s.submission.id}/download`)}
              className="flex items-center justify-between rounded-xl border border-line bg-ink px-4 py-3 text-sm transition hover:border-lime">
              <span className="truncate font-semibold">{s.submission.filename}</span>
              <span className="label shrink-0 pl-3">{fileSize(s.submission.size)} · {fullDate(s.submission.uploaded_at)}</span>
            </a>
          )}
          {canUpload && <UploadButton section={s} onDone={load} />}
        </div>
      ))}
      {!sections.length && (
        <p className="label col-span-full py-10 text-center">
          No upload sections yet. {canUpload ? 'Your supervisor will open them here.' : ''}
        </p>
      )}
    </div>
  );
}
