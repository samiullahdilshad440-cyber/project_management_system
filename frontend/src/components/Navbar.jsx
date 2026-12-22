import { useRef } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useRealtime } from '../context/RealtimeContext';
import { gsap, useGSAP } from '../lib/gsap';
import Avatar from './Avatar';
import NotificationBell from './NotificationBell';

export default function Navbar() {
  const { user, logout } = useAuth();
  const { connected } = useRealtime();
  const ref = useRef(null);

  useGSAP(() => {
    gsap.from(ref.current, { yPercent: -100, duration: 0.8, ease: 'power3.out' });
  }, { scope: ref });

  return (
    <header ref={ref} className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-ink/90 px-6 py-4 backdrop-blur">
      <Link to="/dashboard" className="display text-2xl">
        FYP<span className="text-lime">Portal</span>
      </Link>
      <div className="flex items-center gap-4">
        <span className="label hidden items-center gap-2 md:flex">
          <span className={`h-1.5 w-1.5 rounded-full ${connected ? 'bg-lime' : 'bg-neutral-600'}`} title={connected ? 'Live' : 'Reconnecting'} />
          {user.role} · {user.name}
          {user.department && <span className="text-neutral-600">· {user.department}</span>}
        </span>
        <NotificationBell />
        <Avatar person={user} size="h-8 w-8" />
        <button onClick={logout} className="btn-ghost">Log out</button>
      </div>
    </header>
  );
}
