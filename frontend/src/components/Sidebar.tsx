import { Cpu, LayoutDashboard, SquareTerminal, RefreshCw, Server, ShieldCheck } from 'lucide-react';
import type { SystemCapabilities } from '../types/api';

export type NavTab = 'dashboard' | 'chat' | 'details';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  capabilities: SystemCapabilities | null;
  refreshing: boolean;
  onRefresh: () => void;
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'dashboard', label: 'System Overview', icon: LayoutDashboard },
  { id: 'chat', label: 'AI Assistant', icon: SquareTerminal },
  { id: 'details', label: 'Hardware Details', icon: Server },
];

export function Sidebar({
  activeTab,
  onSelectTab,
  capabilities,
  refreshing,
  onRefresh,
}: SidebarProps) {
  return (
    <aside className="flex w-full flex-col justify-between border-b border-slate-800 bg-slate-900/70 p-4 lg:w-64 lg:border-b-0 lg:border-r">
      <div className="space-y-6">
        <div className="flex items-center gap-3 px-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400 ring-1 ring-cyan-500/30">
            <Cpu className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-sm font-semibold tracking-tight text-slate-100">
              Linux Hardware AI
            </h1>
            <p className="text-xs text-slate-400">Grounded Telemetry</p>
          </div>
        </div>

        <nav className="flex gap-1.5 lg:flex-col">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`flex flex-1 items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors lg:flex-none ${
                  active
                    ? 'bg-cyan-500/15 text-cyan-300 ring-1 ring-cyan-500/30'
                    : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="mt-4 space-y-3 border-t border-slate-800 pt-4 lg:mt-0">
        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs">
          <div className="mb-2 flex items-center justify-between">
            <span className="flex items-center gap-1.5 font-medium text-slate-300">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
              Runtime Status
            </span>
            <span
              className={`h-2 w-2 rounded-full ${
                capabilities?.ollama_available ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
          </div>
          <div className="space-y-1 text-slate-400">
            <div className="flex justify-between">
              <span>Host OS</span>
              <span className="font-mono text-slate-200">
                {capabilities?.platform || 'Unknown'}
              </span>
            </div>
            <div className="flex justify-between">
              <span>Ollama</span>
              <span
                className={
                  capabilities?.ollama_available ? 'text-emerald-400' : 'text-amber-400'
                }
              >
                {capabilities?.ollama_available ? 'Connected' : 'Offline'}
              </span>
            </div>
            <div className="flex justify-between">
              <span>Tools</span>
              <span className="font-mono text-slate-200">
                {capabilities?.registered_tools.length ?? 0} active
              </span>
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          {refreshing ? 'Refreshing Telemetry...' : 'Refresh Hardware'}
        </button>
      </div>
    </aside>
  );
}
