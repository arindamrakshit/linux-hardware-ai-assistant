import { StatusBadge } from '../components/StatusBadge';
import type { SystemOverview, ToolResultMetadata } from '../types/api';

interface HardwareDetailsPageProps {
  overview: SystemOverview | null;
  loading: boolean;
}

function SectionCard({
  title,
  metadata,
  children,
}: {
  title: string;
  metadata: ToolResultMetadata;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
        <div>
          <h3 className="text-base font-semibold text-slate-100">{title}</h3>
          <p className="text-xs font-mono text-slate-500">
            sources: {metadata.sources.length > 0 ? metadata.sources.join(', ') : 'none'}
          </p>
        </div>
        <StatusBadge status={metadata.status} />
      </div>

      {metadata.errors.length > 0 && (
        <div className="mb-3 rounded-lg border border-amber-500/20 bg-amber-500/10 p-2.5 text-xs text-amber-200">
          {metadata.errors.join(' · ')}
        </div>
      )}

      {children}
    </section>
  );
}

function KeyValueGrid({ items }: { items: [string, string | number | null | undefined][] }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {items.map(([label, val]) => (
        <div key={label} className="rounded-lg border border-slate-800/80 bg-slate-950/50 p-3">
          <dt className="text-[11px] uppercase tracking-wider text-slate-500">{label}</dt>
          <dd className="mt-1 font-mono text-sm text-slate-200">
            {val !== null && val !== undefined && val !== '' ? String(val) : 'Unavailable'}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function HardwareDetailsPage({ overview, loading }: HardwareDetailsPageProps) {
  if (loading || !overview) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-sm text-slate-400">
        Loading hardware details...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-slate-100">
          Hardware Details
        </h2>
        <p className="mt-1 text-sm text-slate-400">
          Detailed per-subsystem telemetry. Only verified data from the host is displayed.
        </p>
      </div>

      <SectionCard title="CPU" metadata={overview.cpu.metadata}>
        <KeyValueGrid
          items={[
            ['Model', overview.cpu.model_name],
            ['Vendor', overview.cpu.vendor_id],
            ['Architecture', overview.cpu.architecture],
            ['Physical Cores', overview.cpu.physical_cores],
            ['Logical Threads', overview.cpu.logical_processors],
            ['Max MHz', overview.cpu.max_mhz],
            ['L2 Cache', overview.cpu.l2_cache],
            ['L3 Cache', overview.cpu.l3_cache],
            ['Virtualization', overview.cpu.virtualization],
          ]}
        />
      </SectionCard>

      <SectionCard title="Memory & Upgradeability" metadata={overview.memory_topology.metadata}>
        <KeyValueGrid
          items={[
            ['Installed RAM (GB)', overview.memory_summary.total_gb],
            ['Available RAM (GB)', overview.memory_summary.available_gb],
            ['Max Supported (GB)', overview.memory_topology.max_capacity_gb],
            ['Total Slots', overview.memory_topology.total_slots],
            ['Populated Slots', overview.memory_topology.populated_slots],
            ['Empty Slots', overview.memory_topology.empty_slots],
          ]}
        />
        <p className="mt-3 text-xs text-slate-300">
          Assessment: {overview.memory_topology.upgrade_assessment}
        </p>
      </SectionCard>

      <SectionCard title="Storage Devices" metadata={overview.storage.metadata}>
        {overview.storage.devices.length === 0 ? (
          <p className="text-sm text-slate-400">No block devices detected.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Device</th>
                  <th className="py-2 pr-4">Type</th>
                  <th className="py-2 pr-4">Media</th>
                  <th className="py-2 pr-4">Size (GB)</th>
                  <th className="py-2 pr-4">Model</th>
                  <th className="py-2">Mountpoints</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70 font-mono text-slate-200">
                {overview.storage.devices.map((dev) => (
                  <tr key={dev.name}>
                    <td className="py-2 pr-4">{dev.path || dev.name}</td>
                    <td className="py-2 pr-4">{dev.device_type || '-'}</td>
                    <td className="py-2 pr-4">{dev.media_type || '-'}</td>
                    <td className="py-2 pr-4">{dev.size_gb ?? '-'}</td>
                    <td className="py-2 pr-4">{dev.model || '-'}</td>
                    <td className="py-2">{dev.mountpoints.join(', ') || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>

      <SectionCard title="GPU" metadata={overview.gpu.metadata}>
        {overview.gpu.gpus.length === 0 ? (
          <p className="text-sm text-slate-400">No GPU controllers reported.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {overview.gpu.gpus.map((gpu, idx) => (
              <div
                key={`${gpu.pci_slot || gpu.name || idx}`}
                className="rounded-lg border border-slate-800 bg-slate-950/50 p-3 text-xs"
              >
                <div className="font-semibold text-slate-100">{gpu.name || 'Unknown GPU'}</div>
                <div className="mt-1 space-y-0.5 font-mono text-slate-400">
                  <div>Vendor: {gpu.vendor || 'Unknown'}</div>
                  <div>Driver: {gpu.driver || 'Unknown'}</div>
                  {gpu.vram_total_mb != null && <div>VRAM: {gpu.vram_total_mb} MB</div>}
                </div>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      <SectionCard title="Motherboard & BIOS" metadata={overview.motherboard.metadata}>
        <KeyValueGrid
          items={[
            ['Board Manufacturer', overview.motherboard.manufacturer],
            ['Board Model', overview.motherboard.product_name],
            ['System Vendor', overview.motherboard.system_vendor],
            ['System Product', overview.motherboard.system_product],
            ['BIOS Vendor', overview.motherboard.bios_vendor],
            ['BIOS Version', overview.motherboard.bios_version],
          ]}
        />
      </SectionCard>

      <SectionCard title="Operating System" metadata={overview.os.metadata}>
        <KeyValueGrid
          items={[
            ['Distribution', overview.os.distro_pretty_name || overview.os.distro_name],
            ['Kernel Release', overview.os.kernel_release],
            ['Architecture', overview.os.architecture],
            ['Hostname', overview.os.hostname],
            ['Uptime (s)', overview.os.uptime_seconds],
          ]}
        />
      </SectionCard>
    </div>
  );
}
