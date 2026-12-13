import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import App from '../App';

const MOCK_OVERVIEW = {
  cpu: {
    model_name: 'AMD Ryzen 7 7840U',
    vendor_id: 'AuthenticAMD',
    architecture: 'x86_64',
    physical_cores: 8,
    logical_processors: 16,
    sockets: 1,
    threads_per_core: 2,
    base_mhz: 3300,
    max_mhz: 5132,
    min_mhz: 400,
    l1d_cache: '256 KiB',
    l1i_cache: '256 KiB',
    l2_cache: '8 MiB',
    l3_cache: '16 MiB',
    virtualization: 'AMD-V',
    flags_sample: [],
    metadata: {
      tool_name: 'get_cpu_info',
      sources: ['lscpu -J'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  memory_summary: {
    total_bytes: 16777216000,
    available_bytes: 10334765056,
    used_bytes: 6442450944,
    free_bytes: 4294967296,
    buffers_cache_bytes: 6039797760,
    swap_total_bytes: 8589934592,
    swap_used_bytes: 0,
    swap_free_bytes: 8589934592,
    total_gb: 15.62,
    available_gb: 9.62,
    used_gb: 6.0,
    metadata: {
      tool_name: 'get_memory_summary',
      sources: ['free -b'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  memory_topology: {
    max_capacity_bytes: 68719476736,
    max_capacity_gb: 64,
    total_slots: 2,
    populated_slots: 1,
    empty_slots: 1,
    slots: [],
    upgrade_possible: true,
    upgrade_assessment: '1 empty memory slot(s) detected.',
    metadata: {
      tool_name: 'get_memory_topology',
      sources: ['dmidecode -t memory'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  storage: {
    devices: [
      {
        name: 'nvme0n1',
        path: '/dev/nvme0n1',
        model: 'Samsung SSD 990 PRO 1TB',
        serial: null,
        size_bytes: 1024209543168,
        size_gb: 953.87,
        device_type: 'disk',
        transport: 'nvme',
        media_type: 'NVMe SSD',
        rotational: false,
        removable: false,
        mountpoints: [],
        filesystem: null,
      },
    ],
    total_physical_bytes: 1024209543168,
    total_physical_gb: 953.87,
    metadata: {
      tool_name: 'get_block_devices',
      sources: ['lsblk -J -b'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  gpu: {
    gpus: [
      {
        vendor: 'NVIDIA',
        name: 'GeForce RTX 4060 Laptop GPU',
        pci_slot: '01:00.0',
        driver: 'nvidia',
        vram_total_mb: 8188,
        vram_used_mb: 512,
        temperature_c: 44,
        utilization_percent: 5,
        is_discrete: true,
      },
    ],
    nvidia_smi_available: true,
    metadata: {
      tool_name: 'get_gpu_info',
      sources: ['lspci -vmm -nn', 'nvidia-smi'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  motherboard: {
    manufacturer: 'LENOVO',
    product_name: 'LNVNB161216',
    version: '1.0',
    system_vendor: 'LENOVO',
    system_product: '82Y9',
    bios_vendor: 'LENOVO',
    bios_version: 'KNCN40WW',
    bios_release_date: '03/15/2024',
    metadata: {
      tool_name: 'get_motherboard_info',
      sources: ['dmidecode'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  os: {
    distro_name: 'Ubuntu',
    distro_pretty_name: 'Ubuntu 24.04.1 LTS',
    distro_version: '24.04',
    distro_id: 'ubuntu',
    kernel_release: '6.8.0-45-generic',
    kernel_version: '#45-Ubuntu',
    architecture: 'x86_64',
    hostname: 'thinkpad-dev',
    uptime_seconds: 1200,
    metadata: {
      tool_name: 'get_os_info',
      sources: ['/etc/os-release', 'uname'],
      status: 'available',
      verified: true,
      cached: false,
      collected_at: new Date().toISOString(),
      errors: [],
      notes: [],
    },
  },
  collected_at: new Date().toISOString(),
  summary_notes: [],
};

const MOCK_CAPS = {
  platform: 'Linux',
  is_linux: true,
  distro_name: 'Ubuntu 24.04.1 LTS',
  running_as_root: false,
  sudo_available: true,
  ollama_available: true,
  ollama_base_url: 'http://localhost:11434',
  ollama_models: ['qwen2.5:7b-instruct'],
  configured_model: 'qwen2.5:7b-instruct',
  cloud_llm_enabled: false,
  utilities: [],
  registered_tools: ['get_cpu_info'],
  discovered_at: new Date().toISOString(),
};

describe('App', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        const body = url.includes('capabilities') ? MOCK_CAPS : MOCK_OVERVIEW;
        return Promise.resolve(
          new Response(JSON.stringify(body), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }),
    );
  });

  it('renders dashboard hardware overview cards from API telemetry', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('AMD Ryzen 7 7840U')).toBeInTheDocument();
    });
    expect(screen.getByText('15.62 GB Total')).toBeInTheDocument();
    expect(screen.getByText('Ubuntu 24.04.1 LTS')).toBeInTheDocument();
  });
});
