import { useCallback, useState } from 'react';
import { apiClient } from '../services/api';
import type { ChatMessage } from '../types/api';

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendMessage = useCallback(
    async (text: string, refreshHardware = false) => {
      const trimmed = text.trim();
      if (!trimmed || sending) return;

      const userMsg: ChatMessage = {
        id: `user-${Date.now()}`,
        role: 'user',
        content: trimmed,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, userMsg]);
      setSending(true);
      setError(null);

      try {
        const res = await apiClient.sendChat(trimmed, sessionId, refreshHardware);
        setSessionId(res.session_id);
        const assistantMsg: ChatMessage = {
          id: `assistant-${Date.now()}`,
          role: 'assistant',
          content: res.answer,
          tool_calls: res.tool_calls,
          warnings: res.warnings,
          model_used: res.model_used,
          created_at: res.created_at,
        };
        setMessages((prev) => [...prev, assistantMsg]);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to reach assistant.');
      } finally {
        setSending(false);
      }
    },
    [sending, sessionId],
  );

  const resetChat = useCallback(async () => {
    if (sessionId) {
      try {
        await apiClient.clearHistory(sessionId);
      } catch {
        // ignore cleanup errors
      }
    }
    setMessages([]);
    setSessionId(null);
    setError(null);
  }, [sessionId]);

  return {
    messages,
    sessionId,
    sending,
    error,
    sendMessage,
    resetChat,
  };
}
