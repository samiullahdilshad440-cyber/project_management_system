import { useEffect, useRef, useState } from 'react';
import api, { errMsg } from '../api';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { clock } from '../lib/format';

export default function Chat({ projectId }) {
  const { user } = useAuth();
  const { mode, send, subscribe, markAllRead, connected } = useRealtime();
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [typing, setTyping] = useState(null);
  const [error, setError] = useState('');
  const [hasMore, setHasMore] = useState(false);
  const listRef = useRef(null);
  const stick = useRef(true);
  const lastTyping = useRef(0);

  useEffect(() => {
    api.get(`/projects/${projectId}/messages`).then(({ data }) => {
      setMessages(data);
      setHasMore(data.length === 50);
    });
    markAllRead(`/projects/${projectId}?tab=chat`);
  }, [projectId, markAllRead]);

  useEffect(() => {
    let timer;
    const off = subscribe((evt) => {
      if (evt.type === 'chat.message' && evt.message.project_id === projectId) {
        setMessages((m) => (m.some((x) => x.id === evt.message.id) ? m : [...m, evt.message]));
        setTyping(null);
      }
      if (evt.type === 'chat.typing' && evt.project_id === projectId) {
        setTyping(evt.name);
        clearTimeout(timer);
        timer = setTimeout(() => setTyping(null), 3000);
      }
      if (evt.type === 'error') setError(evt.message);
    });
    return () => { off(); clearTimeout(timer); };
  }, [projectId, subscribe]);

  // Polling mode (no WebSockets): pick up new messages every few seconds.
  useEffect(() => {
    if (mode !== 'poll') return undefined;
    const timer = setInterval(async () => {
      try {
        const { data } = await api.get(`/projects/${projectId}/messages`);
        setMessages((m) => {
          const known = new Set(m.map((x) => x.id));
          const fresh = data.filter((x) => !known.has(x.id));
          return fresh.length ? [...m, ...fresh] : m;
        });
      } catch { /* try again on the next tick */ }
    }, 3000);
    return () => clearInterval(timer);
  }, [mode, projectId]);

  useEffect(() => {
    const el = listRef.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [messages, typing]);

  const loadOlder = async () => {
    const el = listRef.current;
    const before = el.scrollHeight;
    const { data } = await api.get(`/projects/${projectId}/messages`, { params: { before: messages[0]?.created_at } });
    setHasMore(data.length === 50);
    stick.current = false;
    setMessages((m) => [...data, ...m]);
    requestAnimationFrame(() => { el.scrollTop = el.scrollHeight - before; });
  };

  const submit = async (e) => {
    e.preventDefault();
    const body = text.trim();
    if (!body) return;
    setError('');
    setText('');
    stick.current = true;
    if (!send({ type: 'chat.send', project_id: projectId, text: body })) {
      // Socket down: fall back to plain HTTP, the server still fans it out.
      try {
        const { data } = await api.post(`/projects/${projectId}/messages`, { text: body });
        setMessages((m) => (m.some((x) => x.id === data.id) ? m : [...m, data]));
      } catch (err) {
        setError(errMsg(err));
        setText(body);
      }
    }
  };

  const onType = (e) => {
    setText(e.target.value);
    if (Date.now() - lastTyping.current > 2000) {
      lastTyping.current = Date.now();
      send({ type: 'chat.typing', project_id: projectId });
    }
  };

  return (
    <div className="card flex h-[32rem] flex-col !p-0 hover:!border-line">
      <div className="flex items-center justify-between border-b border-line px-5 py-3">
        <span className="display text-2xl">Conversation</span>
        <span className="label flex items-center gap-2">
          <span className={`h-1.5 w-1.5 rounded-full ${connected ? 'bg-lime' : 'bg-neutral-600'}`} />
          {connected ? (mode === 'poll' ? 'Auto-refresh' : 'Live') : 'Offline'}
        </span>
      </div>

      <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto px-5 py-4"
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}>
        {hasMore && (
          <button className="label mx-auto block cursor-pointer hover:text-lime" onClick={loadOlder}>Load older</button>
        )}
        {!messages.length && <p className="label py-16 text-center">No messages yet. Say hello 👋</p>}
        {messages.map((m) => {
          const mine = m.sender_id === user.id;
          return (
            <div key={m.id} className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[75%] rounded-2xl px-4 py-2 ${mine ? 'rounded-br-sm bg-lime text-black' : 'rounded-bl-sm border border-line bg-ink'}`}>
                {!mine && (
                  <p className="text-[10px] font-bold uppercase tracking-[0.15em] text-lime">
                    {m.sender_name} · {m.sender_role}
                  </p>
                )}
                <p className="whitespace-pre-wrap break-words text-sm">{m.text}</p>
                <p className={`mt-0.5 text-right text-[10px] ${mine ? 'text-black/60' : 'text-neutral-500'}`}>{clock(m.created_at)}</p>
              </div>
            </div>
          );
        })}
        {typing && <p className="label animate-pulse">{typing} is typing…</p>}
      </div>

      <form onSubmit={submit} className="flex gap-2 border-t border-line p-3">
        <input className="input" placeholder="Write a message…" value={text} onChange={onType} maxLength={4000} />
        <button className="btn shrink-0" disabled={!text.trim()}>Send</button>
      </form>
      {error && <p className="px-5 pb-3 text-sm text-red-400">{error}</p>}
    </div>
  );
}
