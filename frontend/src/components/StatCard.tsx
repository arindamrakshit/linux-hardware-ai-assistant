import type { LucideIcon } from 'lucide-react';
import type { AvailabilityStatus } from '../types/api';
import { StatusBadge } from './StatusBadge';

interface StatCardProps {
  title: string;
  value: string;
  subtitle: string;
  icon: LucideIcon;
  status: AvailabilityStatus;
  source?: string;
}

export function StatCard({ title, value, subtitle, icon: Icon, status, source }: StatCardProps) {
  return (
    <div className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-5 transition hover:border-slate-700">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="rounded-lg bg-slate-800 p-2 text-cyan-400">
            <Icon className="h-4 w-4" />
          </div>
          <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
            {title}
          </span>
        </div>
        <StatusBadge status={status} />
      </div>

      <div className="mt-4">
        <div className="truncate text-lg font-semibold text-slate-100" title={value}>
          {value}
        </div>
        <p className="mt-1 truncate text-xs text-slate-400" title={subtitle}>
          {subtitle}
        </p>
      </div>

      {source && (
        <div className="mt-3 border-t border-slate-800/80 pt-2 text-[11px] font-mono text-slate-500">
          source: {source}
        </div>
      )}
    </div>
  );
}
