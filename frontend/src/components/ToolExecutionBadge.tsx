import { CheckCircle2, AlertTriangle, Database } from 'lucide-react';
import type { ToolCallRecord } from '../types/api';

interface ToolExecutionBadgeProps {
  record: ToolCallRecord;
}

export function ToolExecutionBadge({ record }: ToolExecutionBadgeProps) {
  const ok = record.verified;
  return (
    <span
      title={record.error || `Sources: ${record.sources.join(', ') || 'none'}`}
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 font-mono text-[11px] ${
        ok
          ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
          : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
      }`}
    >
      {ok ? (
        <CheckCircle2 className="h-3 w-3 shrink-0" />
      ) : (
        <AlertTriangle className="h-3 w-3 shrink-0" />
      )}
      <span>{record.tool_name}</span>
      {record.cached && <Database className="h-2.5 w-2.5 opacity-75" />}
      <span className="text-slate-400">{record.duration_ms.toFixed(0)}ms</span>
    </span>
  );
}
