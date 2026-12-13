import { Cpu, HardDrive, MemoryStick, Monitor, CircuitBoard, Terminal } from 'lucide-react';
import { StatCard } from '../components/StatCard';
import { StatusBadge } from '../components/StatusBadge';
import type { SystemCapabilities, SystemOverview } from '../types/api';

interface DashboardPageProps {
  overview: SystemOverview | null;
  capabilities: SystemCapabilities | null;
  loading: boolean;
  error: string | null;
}

export function DashboardPage({ overview, capabilities, loading, error }: DashboardPageProps) {
  if (loading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div
            key={idx}
            className="h-36 animate-pulse rounded-xl border border-slate-800 bg-slate-900/50"
          />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-5 text-sm text-rose-200">
        Failed to load system overview: {error}
      </div>
    );
  }

  if (!overview) {
    return null;
  }

  const primaryDisk = overview.storage.devices.find((d) => d.device_type === 'disk');
  const primaryGpu = overview.gpu.gpus[0];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-slate-100">
          System Overview
        </h2>
        <p className="mt-1 text-sm text-slate-400">
          Live read-only hardware inspection with strict provenance tracking.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard
          title="Processor"
          icon={Cpu}
          status={overview.cpu.metadata.status}
          value={overview.cpu.model_name || 'Unavailable'}
          subtitle={
            overview.cpu.physical_cores
              ? `${overview.cpu.physical_cores} cores / ${overview.cpu.logical_processors ?? '?'} threads`
              : 'CPU topology unavailable'
          }
          source={overview.cpu.metadata.sources[0]}
        />

        <StatCard
          title="Memory (RAM)"
          icon={MemoryStick}
          status={overview.memory_summary.metadata.status}
          value={
            overview.memory_summary.total_gb != null
              ? `${overview.memory_summary.total_gb} GB Total`
              : 'Unavailable'
          }
          subtitle={
            overview.memory_topology.total_slots != null
              ? `${overview.memory_topology.populated_slots ?? '?'}/${overview.memory_topology.total_slots} slots populated`
              : overview.memory_summary.available_gb != null
                ? `${overview.memory_summary.available_gb} GB available`
                : 'Slot topology unverified'
          }
          source={overview.memory_summary.metadata.sources[0]}
        />

        <StatCard
          title="Storage"
          icon={HardDrive}
          status={overview.storage.metadata.status}
          value={
            overview.storage.total_physical_gb != null
              ? `${overview.storage.total_physical_gb} GB`
              : 'Unavailable'
          }
          subtitle={
            primaryDisk
              ? `${primaryDisk.media_type || 'Disk'} (${primaryDisk.model || primaryDisk.name})`
              : 'No block devices reported'
          }
          source={overview.storage.metadata.sources[0]}
        />

        <StatCard
          title="Graphics (GPU)"
          icon={Monitor}
          status={overview.gpu.metadata.status}
          value={primaryGpu?.name || 'Unavailable'}
          subtitle={
            primaryGpu?.vram_total_mb != null
              ? `${primaryGpu.vram_total_mb} MB VRAM · ${primaryGpu.driver || 'driver unknown'}`
              : primaryGpu?.driver
                ? `Driver: ${primaryGpu.driver}`
                : 'GPU details unavailable'
          }
          source={overview.gpu.metadata.sources.join(', ') || undefined}
        />

        <StatCard
          title="Motherboard & BIOS"
          icon={CircuitBoard}
          status={overview.motherboard.metadata.status}
          value={
            overview.motherboard.product_name ||
            overview.motherboard.system_product ||
            'Unavailable'
          }
          subtitle={
            overview.motherboard.bios_version
              ? `BIOS ${overview.motherboard.bios_version}`
              : 'BIOS metadata unavailable'
          }
          source={overview.motherboard.metadata.sources[0]}
        />

        <StatCard
          title="Operating System"
          icon={Terminal}
          status={overview.os.metadata.status}
          value={overview.os.distro_pretty_name || overview.os.distro_name || 'Unavailable'}
          subtitle={
            overview.os.kernel_release
              ? `Kernel ${overview.os.kernel_release} (${overview.os.architecture || ''})`
              : 'Kernel metadata unavailable'
          }
          source={overview.os.metadata.sources[0]}
        />
      </div>

      {capabilities && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-200">
                System Inspection Capabilities
              </h3>
              <p className="text-xs text-slate-400">
                Detected utilities and local LLM readiness at startup.
              </p>
            </div>
            <StatusBadge status={capabilities.is_linux ? 'available' : 'unavailable'} />
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {capabilities.utilities.map((util) => (
              <div
                key={util.name}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs"
              >
                <span className="font-mono text-slate-200">{util.name}</span>
                <span
                  className={util.available ? 'text-emerald-400' : 'text-slate-500'}
                >
                  {util.available ? 'ready' : 'missing'}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
