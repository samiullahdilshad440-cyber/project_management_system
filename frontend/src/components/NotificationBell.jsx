import { useEffect, useRef, useState } from 'react';
import { useRealtime } from '../context/RealtimeContext';
import { timeAgo } from '../lib/format';

const KIND = { chat: 'Chat', project: 'Project', review: 'Review', upload: 'Upload' };

export default function NotificationBell() {
  const { notifications, unread, openNotification, markAllRead } = useRealtime();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen(!open)} aria-label={`Notifications, ${unread} unread`}
        className="relative flex h-9 w-9 cursor-pointer items-center justify-center rounded-full border border-line transition hover:border-lime">
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0" />
        </svg>
        {unread > 0 && (
          <span className="absolute -top-1 -right-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-lime px-1 text-[10px] font-bold text-black">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-3 w-[22rem] overflow-hidden rounded-2xl border border-line bg-panel shadow-2xl shadow-black">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <span className="display text-xl">Notifications</span>
            {unread > 0 && (
              <button className="label cursor-pointer hover:text-lime" onClick={() => markAllRead()}>Mark all read</button>
            )}
          </div>
          <ul className="max-h-96 overflow-y-auto">
            {notifications.map((n) => (
              <li key={n.id}>
                <button onClick={() => { openNotification(n); setOpen(false); }}
                  className={`flex w-full cursor-pointer gap-3 border-b border-line/60 px-4 py-3 text-left transition hover:bg-ink ${n.read ? 'opacity-60' : ''}`}>
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${n.read ? 'bg-transparent' : 'bg-lime'}`} />
                  <span className="min-w-0 flex-1">
                    <span className="label !text-[10px]">{KIND[n.kind] || n.kind} · {timeAgo(n.created_at)}</span>
                    <span className="block text-sm font-semibold">{n.title}</span>
                    {n.body && <span className="block truncate text-xs text-neutral-400">{n.body}</span>}
                  </span>
                </button>
              </li>
            ))}
            {!notifications.length && <li className="label px-4 py-8 text-center">Nothing yet</li>}
          </ul>
        </div>
      )}
    </div>
  );
}
