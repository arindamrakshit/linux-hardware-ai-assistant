import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '../services/api';
import type { SystemCapabilities, SystemOverview } from '../types/api';

export function useHardware() {
  const [overview, setOverview] = useState<SystemOverview | null>(null);
  const [capabilities, setCapabilities] = useState<SystemCapabilities | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (forceRefresh = false) => {
    if (forceRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);

    try {
      const [ov, caps] = await Promise.all([
        apiClient.getOverview(forceRefresh),
        apiClient.getCapabilities(),
      ]);
      setOverview(ov);
      setCapabilities(caps);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load hardware telemetry.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void load(false);
  }, [load]);

  return {
    overview,
    capabilities,
    loading,
    refreshing,
    error,
    refresh: () => load(true),
  };
}
