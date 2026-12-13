import type { ChatResponse, SystemCapabilities, SystemOverview } from '../types/api';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        detail = String(errBody.detail);
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export const apiClient = {
  getOverview: (refresh = false) =>
    requestJson<SystemOverview>(`/api/hardware/overview?refresh=${refresh}`),
  getCapabilities: () =>
    requestJson<SystemCapabilities>('/api/system/capabilities'),
  sendChat: (message: string, sessionId: string | null, refreshHardware = false) =>
    requestJson<ChatResponse>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        session_id: sessionId,
        refresh_hardware: refreshHardware,
      }),
    }),
  clearHistory: (sessionId: string) =>
    requestJson<{ deleted: boolean }>(`/api/chat/history/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),
};
