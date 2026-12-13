import type { AvailabilityStatus } from '../types/api';

interface StatusBadgeProps {
  status: AvailabilityStatus | string;
}

const STYLE_MAP: Record<string, string> = {
  available: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  partial: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  permission_denied: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  unavailable: 'bg-slate-700/40 text-slate-300 border-slate-600/40',
  error: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const cls = STYLE_MAP[status] || STYLE_MAP.unavailable;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium uppercase tracking-wider ${cls}`}
    >
      {status.replace('_', ' ')}
    </span>
  );
}
