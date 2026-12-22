import { useRef } from 'react';
import { useRealtime } from '../context/RealtimeContext';
import { gsap, useGSAP } from '../lib/gsap';

function Toast({ n }) {
  const { openNotification, dismissToast } = useRealtime();
  const ref = useRef(null);
  useGSAP(() => {
    gsap.from(ref.current, { x: 60, opacity: 0, duration: 0.5, ease: 'power3.out' });
  }, { scope: ref });

  return (
    <div ref={ref} className="card flex w-80 cursor-pointer gap-3 !border-lime/60 !p-4 shadow-2xl shadow-black"
      onClick={() => openNotification(n)}>
      <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-lime" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-bold">{n.title}</p>
        {n.body && <p className="mt-0.5 line-clamp-2 text-xs text-neutral-400">{n.body}</p>}
      </div>
      <button className="label hover:text-white" aria-label="Dismiss"
        onClick={(e) => { e.stopPropagation(); dismissToast(n.id); }}>✕</button>
    </div>
  );
}

export default function Toasts() {
  const { toasts } = useRealtime();
  return (
    <div className="fixed right-5 bottom-5 z-50 flex flex-col gap-3" aria-live="polite">
      {toasts.map((n) => <Toast key={n.id} n={n} />)}
    </div>
  );
}
