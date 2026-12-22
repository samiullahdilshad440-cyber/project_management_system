import { useEffect, useRef, useState } from 'react';

// Value is a local "YYYY-MM-DDTHH:mm" string (same as <input type="datetime-local">), or ''.

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'];
const HOURS = Array.from({ length: 12 }, (_, i) => String(i + 1));
const MINUTES = Array.from({ length: 60 }, (_, i) => String(i).padStart(2, '0'));
const PERIODS = ['AM', 'PM'];
const ITEM = 40; // px height of one wheel row
const VISIBLE = 5;

const pad = (n) => String(n).padStart(2, '0');
const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
const toValue = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const parse = (v) => (v ? new Date(v) : null);

function defaultDate() {
  const d = new Date();
  d.setDate(d.getDate() + 7);
  d.setHours(23, 59, 0, 0);
  return d;
}

function formatDeadline(v) {
  const d = parse(v);
  if (!d) return '';
  return d.toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' });
}

/** One scrolling column of the alarm-style time picker. */
function Wheel({ items, index, onChange, label }) {
  const ref = useRef(null);
  const timer = useRef(null);
  const mounted = useRef(false);

  // Keep the wheel lined up with the selected value (on open, and after clicks/keys).
  useEffect(() => {
    const el = ref.current;
    if (el && Math.round(el.scrollTop / ITEM) !== index) {
      el.scrollTo({ top: index * ITEM, behavior: mounted.current ? 'smooth' : 'auto' });
    }
    mounted.current = true;
  }, [index]);

  useEffect(() => () => clearTimeout(timer.current), []);

  // Commit the row under the highlight once scrolling stops. A programmatic scroll
  // ends on the current index, so it never triggers a change by itself.
  const onScroll = () => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      const el = ref.current;
      if (!el) return;
      const i = Math.max(0, Math.min(items.length - 1, Math.round(el.scrollTop / ITEM)));
      if (i !== index) onChange(i);
    }, 120);
  };

  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); onChange(Math.min(items.length - 1, index + 1)); }
    if (e.key === 'ArrowUp') { e.preventDefault(); onChange(Math.max(0, index - 1)); }
  };

  return (
    <div
      ref={ref}
      role="listbox"
      aria-label={label}
      tabIndex={0}
      onScroll={onScroll}
      onKeyDown={onKey}
      className="wheel relative z-10 w-16 snap-y snap-mandatory overflow-y-scroll outline-none focus-visible:ring-1 focus-visible:ring-lime/60 rounded-lg"
      style={{ height: ITEM * VISIBLE, paddingBlock: ITEM * Math.floor(VISIBLE / 2) }}
    >
      {items.map((it, i) => {
        const dist = Math.abs(i - index);
        return (
          <div
            key={it}
            role="option"
            aria-selected={i === index}
            onClick={() => onChange(i)}
            className={`flex snap-center cursor-pointer select-none items-center justify-center font-display tabular-nums transition-all duration-150 ${
              i === index ? 'text-3xl text-lime' : dist === 1 ? 'text-xl text-neutral-400' : 'text-lg text-neutral-600'
            }`}
            style={{ height: ITEM }}
          >
            {it}
          </div>
        );
      })}
    </div>
  );
}

function Calendar({ selected, onPick, min }) {
  const [view, setView] = useState(() => new Date(selected.getFullYear(), selected.getMonth(), 1));
  const first = view.getDay();
  const days = new Date(view.getFullYear(), view.getMonth() + 1, 0).getDate();
  const today = new Date();
  const minDay = new Date(min.getFullYear(), min.getMonth(), min.getDate());
  const atMinMonth = view.getFullYear() === min.getFullYear() && view.getMonth() === min.getMonth();
  const cells = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const move = (n) => setView(new Date(view.getFullYear(), view.getMonth() + n, 1));

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <button type="button" onClick={() => move(-1)} disabled={atMinMonth} aria-label="Previous month"
          className="grid h-8 w-8 place-items-center rounded-full border border-line text-neutral-300 transition hover:border-lime hover:text-lime disabled:opacity-30 disabled:hover:border-line disabled:hover:text-neutral-300 cursor-pointer">‹</button>
        <p className="font-display text-xl uppercase tracking-wide">{MONTHS[view.getMonth()]} <span className="text-neutral-500">{view.getFullYear()}</span></p>
        <button type="button" onClick={() => move(1)} aria-label="Next month"
          className="grid h-8 w-8 place-items-center rounded-full border border-line text-neutral-300 transition hover:border-lime hover:text-lime cursor-pointer">›</button>
      </div>
      <div className="grid grid-cols-7 gap-y-1 text-center">
        {WEEKDAYS.map((w) => <span key={w} className="label py-1 !tracking-normal">{w}</span>)}
        {cells.map((d, i) => {
          if (!d) return <span key={`e${i}`} />;
          const date = new Date(view.getFullYear(), view.getMonth(), d);
          const isSel = sameDay(date, selected);
          const isToday = sameDay(date, today);
          const past = date < minDay;
          return (
            <button
              type="button"
              key={d}
              disabled={past}
              onClick={() => onPick(date)}
              aria-pressed={isSel}
              aria-label={date.toDateString()}
              className={`mx-auto grid h-9 w-9 place-items-center rounded-full text-sm tabular-nums transition cursor-pointer disabled:cursor-not-allowed disabled:text-neutral-700 ${
                isSel ? 'bg-lime font-bold text-black' : isToday ? 'border border-lime/60 text-lime hover:bg-lime/10' : 'text-neutral-200 hover:bg-white/10'
              }`}
            >
              {d}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function PickerSheet({ value, onDone, onClose, onClear }) {
  const [draft, setDraft] = useState(() => parse(value) || defaultDate());
  const now = new Date();
  const h24 = draft.getHours();
  const hourIdx = (h24 % 12 || 12) - 1;
  const periodIdx = h24 >= 12 ? 1 : 0;

  const update = (fn) => setDraft((d) => { const n = new Date(d); fn(n); return n; });
  const setHour = (i) => update((d) => d.setHours(((i + 1) % 12) + (periodIdx ? 12 : 0)));
  const setMinute = (i) => update((d) => d.setMinutes(i));
  const setPeriod = (i) => update((d) => d.setHours((d.getHours() % 12) + (i ? 12 : 0)));
  const pickDay = (day) => update((d) => d.setFullYear(day.getFullYear(), day.getMonth(), day.getDate()));
  const quick = (days, h = 23, m = 59) => {
    const d = new Date();
    d.setDate(d.getDate() + days);
    d.setHours(h, m, 0, 0);
    setDraft(d);
  };

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const inPast = draft <= now;

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 backdrop-blur-sm sm:items-center" onMouseDown={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Choose deadline"
        onMouseDown={(e) => e.stopPropagation()}
        className="picker-in max-h-[94dvh] w-full max-w-md overflow-y-auto rounded-t-3xl border border-line bg-panel p-5 shadow-2xl sm:rounded-3xl"
      >
        <div className="mb-3 flex items-center justify-between">
          <div>
            <p className="label">Deadline</p>
            <p className="mt-1 text-sm text-neutral-200">{formatDeadline(toValue(draft))}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="grid h-8 w-8 place-items-center rounded-full text-neutral-400 hover:bg-white/10 hover:text-white cursor-pointer">✕</button>
        </div>

        <div className="mb-3 flex flex-wrap gap-2">
          {[['Today', 0], ['Tomorrow', 1], ['In 3 days', 3], ['In 1 week', 7], ['In 2 weeks', 14]].map(([t, n]) => (
            <button type="button" key={t} onClick={() => quick(n)} className="chip cursor-pointer text-neutral-300 hover:border-lime hover:text-lime">{t}</button>
          ))}
        </div>

        <Calendar selected={draft} onPick={pickDay} min={now} />

        <div className="relative mt-4 flex items-center justify-center gap-1 rounded-2xl border border-line bg-ink py-2">
          {/* highlight band behind the selected row, like a phone alarm */}
          <div className="pointer-events-none absolute inset-x-3 top-1/2 -translate-y-1/2 rounded-xl border border-lime/40 bg-lime/5" style={{ height: ITEM }} />
          <div className="pointer-events-none absolute inset-x-0 top-0 z-20 h-16 rounded-t-2xl bg-gradient-to-b from-ink to-transparent" />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 z-20 h-16 rounded-b-2xl bg-gradient-to-t from-ink to-transparent" />
          <Wheel label="Hour" items={HOURS} index={hourIdx} onChange={setHour} />
          <span className="relative z-10 pb-1 font-display text-3xl text-lime">:</span>
          <Wheel label="Minute" items={MINUTES} index={draft.getMinutes()} onChange={setMinute} />
          <Wheel label="AM or PM" items={PERIODS} index={periodIdx} onChange={setPeriod} />
        </div>

        {inPast && <p className="mt-3 text-xs text-red-400">This time has already passed. Pick a later time.</p>}

        <div className="mt-4 flex items-center justify-between gap-3">
          <button type="button" className="btn-ghost" onClick={onClear}>No deadline</button>
          <div className="flex gap-2">
            <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
            <button type="button" className="btn disabled:opacity-40" disabled={inPast} onClick={() => onDone(toValue(draft))}>Set deadline</button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Button that shows the chosen deadline and opens a calendar + alarm-style time picker. */
export default function DateTimePicker({ value, onChange }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="input flex items-center justify-between gap-2 text-left cursor-pointer hover:border-lime/60"
        aria-label="Deadline"
      >
        <span className={value ? 'text-white' : 'text-neutral-500'}>{value ? `Due ${formatDeadline(value)}` : 'Set a deadline (optional)'}</span>
        <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-lime" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 10h18" /><circle cx="16" cy="16" r="2.5" />
        </svg>
      </button>
      {open && (
        <PickerSheet
          value={value}
          onClose={() => setOpen(false)}
          onClear={() => { onChange(''); setOpen(false); }}
          onDone={(v) => { onChange(v); setOpen(false); }}
        />
      )}
    </>
  );
}
