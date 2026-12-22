import { initials } from '../lib/format';

export default function Avatar({ person, size = 'h-9 w-9', online }) {
  if (!person) return null;
  return (
    <span className={`relative inline-flex shrink-0 ${size}`}>
      {person.avatar ? (
        <img src={person.avatar} alt="" referrerPolicy="no-referrer" className="h-full w-full rounded-full object-cover" />
      ) : (
        <span className="flex h-full w-full items-center justify-center rounded-full bg-line text-xs font-bold text-lime">
          {initials(person.name)}
        </span>
      )}
      {online !== undefined && (
        <span className={`absolute -right-0.5 -bottom-0.5 h-2.5 w-2.5 rounded-full border-2 border-panel ${online ? 'bg-lime' : 'bg-neutral-600'}`} />
      )}
    </span>
  );
}
