const STYLES = {
  pending: ['Awaiting review', 'border-yellow-300/40 text-yellow-300'],
  approved: ['Approved', 'border-lime/50 text-lime'],
  changes_requested: ['Changes requested', 'border-orange-400/50 text-orange-400'],
  rejected: ['Rejected', 'border-red-400/50 text-red-400'],
};

export default function StatusBadge({ status }) {
  const [label, cls] = STYLES[status] || [status, 'text-neutral-400'];
  return <span className={`chip ${cls}`}>{label}</span>;
}
