export type AvailabilityStatus =
  | 'available'
  | 'partial'
  | 'unavailable'
  | 'permission_denied'
  | 'error';

export interface ToolResultMetadata {
  tool_name: string;
  sources: string[];
  status: AvailabilityStatus;
  verified: boolean;
  cached: boolean;
  collected_at: string;
  errors: string[];
  notes: string[];
}

export interface CPUInfo {
  model_name: string | null;
  vendor_id: string | null;
  architecture: string | null;
  physical_cores: number | null;
  logical_processors: number | null;
  sockets: number | null;
  threads_per_core: number | null;
  base_mhz: number | null;
  max_mhz: number | null;
  min_mhz: number | null;
  l1d_cache: string | null;
  l1i_cache: string | null;
  l2_cache: string | null;
  l3_cache: string | null;
  virtualization: string | null;
  flags_sample: string[];
  metadata: ToolResultMetadata;
}

export interface MemorySummary {
  total_bytes: number | null;
  available_bytes: number | null;
  used_bytes: number | null;
  free_bytes: number | null;
  buffers_cache_bytes: number | null;
  swap_total_bytes: number | null;
  swap_used_bytes: number | null;
  swap_free_bytes: number | null;
  total_gb: number | null;
  available_gb: number | null;
  used_gb: number | null;
  metadata: ToolResultMetadata;
}

export interface MemorySlotInfo {
  locator: string | null;
  bank_locator: string | null;
  populated: boolean;
  size_bytes: number | null;
  size_gb: number | null;
  memory_type: string | null;
  form_factor: string | null;
  speed_mts: number | null;
  configured_speed_mts: number | null;
  manufacturer: string | null;
  part_number: string | null;
}

export interface MemoryTopology {
  max_capacity_bytes: number | null;
  max_capacity_gb: number | null;
  total_slots: number | null;
  populated_slots: number | null;
  empty_slots: number | null;
  slots: MemorySlotInfo[];
  upgrade_possible: boolean | null;
  upgrade_assessment: string;
  metadata: ToolResultMetadata;
}

export interface BlockDeviceInfo {
  name: string;
  path: string | null;
  model: string | null;
  serial: string | null;
  size_bytes: number | null;
  size_gb: number | null;
  device_type: string | null;
  transport: string | null;
  media_type: string | null;
  rotational: boolean | null;
  removable: boolean | null;
  mountpoints: string[];
  filesystem: string | null;
}

export interface StorageInfo {
  devices: BlockDeviceInfo[];
  total_physical_bytes: number | null;
  total_physical_gb: number | null;
  metadata: ToolResultMetadata;
}

export interface GPUDeviceInfo {
  vendor: string | null;
  name: string | null;
  pci_slot: string | null;
  driver: string | null;
  vram_total_mb: number | null;
  vram_used_mb: number | null;
  temperature_c: number | null;
  utilization_percent: number | null;
  is_discrete: boolean | null;
}

export interface GPUInfo {
  gpus: GPUDeviceInfo[];
  nvidia_smi_available: boolean;
  metadata: ToolResultMetadata;
}

export interface MotherboardInfo {
  manufacturer: string | null;
  product_name: string | null;
  version: string | null;
  system_vendor: string | null;
  system_product: string | null;
  bios_vendor: string | null;
  bios_version: string | null;
  bios_release_date: string | null;
  metadata: ToolResultMetadata;
}

export interface OSInfo {
  distro_name: string | null;
  distro_pretty_name: string | null;
  distro_version: string | null;
  distro_id: string | null;
  kernel_release: string | null;
  kernel_version: string | null;
  architecture: string | null;
  hostname: string | null;
  uptime_seconds: number | null;
  metadata: ToolResultMetadata;
}

export interface SystemOverview {
  cpu: CPUInfo;
  memory_summary: MemorySummary;
  memory_topology: MemoryTopology;
  storage: StorageInfo;
  gpu: GPUInfo;
  motherboard: MotherboardInfo;
  os: OSInfo;
  collected_at: string;
  summary_notes: string[];
}

export interface UtilityStatus {
  name: string;
  available: boolean;
  path: string | null;
  requires_privilege: boolean;
  note: string | null;
}

export interface SystemCapabilities {
  platform: string;
  is_linux: boolean;
  distro_name: string | null;
  running_as_root: boolean;
  sudo_available: boolean;
  ollama_available: boolean;
  ollama_base_url: string;
  ollama_models: string[];
  configured_model: string;
  cloud_llm_enabled: boolean;
  utilities: UtilityStatus[];
  registered_tools: string[];
  discovered_at: string;
}

export interface ToolCallRecord {
  tool_name: string;
  arguments: Record<string, unknown>;
  status: string;
  sources: string[];
  verified: boolean;
  cached: boolean;
  duration_ms: number;
  error?: string | null;
}

export interface ChatResponse {
  session_id: string;
  answer: string;
  model_used: string;
  provider: string;
  tool_calls: ToolCallRecord[];
  warnings: string[];
  created_at: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  tool_calls?: ToolCallRecord[];
  warnings?: string[];
  model_used?: string;
  created_at: string;
}
