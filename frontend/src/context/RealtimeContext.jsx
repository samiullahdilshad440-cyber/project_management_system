import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import api, { wsUrl } from '../api';
import { useAuth } from './AuthContext';

const RealtimeContext = createContext(null);

// On serverless hosts (Vercel) there are no WebSockets, so VITE_REALTIME=poll makes the
// app check for new notifications and chat messages every few seconds instead.
const MODE = import.meta.env.VITE_REALTIME === 'poll' ? 'poll' : 'ws';
// eslint-disable-next-line react-refresh/only-export-components
export const useRealtime = () => useContext(RealtimeContext);

/**
 * One WebSocket per signed-in user. Carries chat messages, typing hints and
 * notifications. Components listen with `subscribe(fn)` and send with `send(obj)`.
 */
export function RealtimeProvider({ children }) {
  const { user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [connected, setConnected] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unread, setUnread] = useState(0);
  const [toasts, setToasts] = useState([]);
  const wsRef = useRef(null);
  const listeners = useRef(new Set());
  const pathRef = useRef(location.pathname);
  useEffect(() => { pathRef.current = location.pathname; }, [location.pathname]);

  const dismissToast = useCallback((id) => setToasts((t) => t.filter((x) => x.id !== id)), []);

  const markRead = useCallback(async (n) => {
    if (n.read) return;
    setNotifications((list) => list.map((x) => (x.id === n.id ? { ...x, read: true } : x)));
    setUnread((u) => Math.max(0, u - 1));
    await api.post(`/notifications/${n.id}/read`).catch(() => {});
  }, []);

  const markAllRead = useCallback(async (link) => {
    let cleared = 0;
    setNotifications((list) =>
      list.map((x) => {
        if (!x.read && (!link || x.link === link)) { cleared += 1; return { ...x, read: true }; }
        return x;
      })
    );
    const { data } = await api.post('/notifications/read', { link: link || null }).catch(() => ({ data: {} }));
    setUnread((u) => Math.max(0, link ? u - (data.updated ?? cleared) : 0));
  }, []);

  const handleEvent = useCallback((evt) => {
    if (evt.type === 'notification') {
      const n = evt.notification;
      // Already looking at that chat? Don't nag, just mark it read.
      const target = n.link?.split('?')[0];
      const viewingChat = n.kind === 'chat' && target && pathRef.current === target;
      if (viewingChat) {
        api.post(`/notifications/${n.id}/read`).catch(() => {});
        setNotifications((list) => [{ ...n, read: true }, ...list].slice(0, 40));
      } else {
        setNotifications((list) => [n, ...list].slice(0, 40));
        setUnread((u) => u + 1);
        setToasts((t) => [...t, n].slice(-4));
        setTimeout(() => dismissToast(n.id), 6000);
      }
    }
    listeners.current.forEach((fn) => fn(evt));
  }, [dismissToast]);

  // Polling mode: fetch notifications regularly and replay new ones as events.
  useEffect(() => {
    if (!user || MODE !== 'poll') return undefined;
    const seen = new Set();
    let first = true;
    let stopped = false;
    const poll = async () => {
      try {
        const { data } = await api.get('/notifications');
        if (stopped) return;
        if (first) {
          data.items.forEach((n) => seen.add(n.id));
          setNotifications(data.items);
          setUnread(data.unread);
          first = false;
        } else {
          data.items.filter((n) => !seen.has(n.id)).reverse().forEach((n) => {
            seen.add(n.id);
            handleEvent({ type: 'notification', notification: n });
          });
        }
        setConnected(true);
      } catch {
        setConnected(false);
      }
    };
    poll();
    const timer = setInterval(poll, 5000);
    return () => {
      stopped = true;
      clearInterval(timer);
      setNotifications([]);
      setUnread(0);
    };
  }, [user, handleEvent]);

  useEffect(() => {
    if (!user || MODE !== 'ws') return undefined;
    let closed = false;
    let retry = 0;
    let timer;
    let ping;

    api.get('/notifications').then(({ data }) => {
      setNotifications(data.items);
      setUnread(data.unread);
    }).catch(() => {});

    const retryLater = () => {
      retry += 1;
      timer = setTimeout(connect, Math.min(1000 * 2 ** retry, 15000));
    };

    const connect = async () => {
      let url;
      try {
        url = await wsUrl();
      } catch {
        if (!closed) retryLater();
        return;
      }
      if (closed) return;
      const ws = new WebSocket(url);
      wsRef.current = ws;
      ws.onopen = () => {
        retry = 0;
        setConnected(true);
        ping = setInterval(() => ws.readyState === 1 && ws.send('{"type":"ping"}'), 25000);
      };
      ws.onmessage = (e) => {
        try { handleEvent(JSON.parse(e.data)); } catch { /* ignore bad frames */ }
      };
      ws.onclose = (e) => {
        setConnected(false);
        clearInterval(ping);
        if (closed || e.code === 4401) return;
        retryLater();
      };
    };
    connect();

    return () => {
      closed = true;
      clearTimeout(timer);
      clearInterval(ping);
      wsRef.current?.close();
      wsRef.current = null;
      setNotifications([]);
      setUnread(0);
    };
  }, [user, handleEvent]);

  const send = useCallback((obj) => {
    const ws = wsRef.current;
    if (ws?.readyState !== WebSocket.OPEN) return false;
    ws.send(JSON.stringify(obj));
    return true;
  }, []);

  const subscribe = useCallback((fn) => {
    listeners.current.add(fn);
    return () => listeners.current.delete(fn);
  }, []);

  const openNotification = useCallback((n) => {
    markRead(n);
    dismissToast(n.id);
    if (n.link) navigate(n.link);
  }, [markRead, dismissToast, navigate]);

  return (
    <RealtimeContext.Provider
      value={{ mode: MODE, connected, notifications, unread, toasts, send, subscribe, markRead, markAllRead, openNotification, dismissToast }}
    >
      {children}
    </RealtimeContext.Provider>
  );
}
