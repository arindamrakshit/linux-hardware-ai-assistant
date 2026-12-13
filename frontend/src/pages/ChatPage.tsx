import { useState, type FormEvent } from 'react';
import { Bot, Check, Copy, Send, Trash2, User, AlertCircle } from 'lucide-react';
import { ToolExecutionBadge } from '../components/ToolExecutionBadge';
import type { ChatMessage } from '../types/api';

interface ChatPageProps {
  messages: ChatMessage[];
  sending: boolean;
  error: string | null;
  onSend: (text: string) => Promise<void>;
  onReset: () => Promise<void>;
}

const SUGGESTED_QUESTIONS = [
  'How much RAM do I have?',
  'Can I upgrade my RAM?',
  'Is my SSD NVMe or SATA?',
  'Which processor do I have and how many cores?',
  'Which GPU is installed?',
  'What is my Linux distribution and kernel?',
];

export function ChatPage({ messages, sending, error, onSend, onReset }: ChatPageProps) {
  const [input, setInput] = useState('');
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    const text = input;
    setInput('');
    await onSend(text);
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col rounded-xl border border-slate-800 bg-slate-900/50">
      <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3.5">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Hardware Q&amp;A Assistant
          </h2>
          <p className="text-xs text-slate-400">
            Answers are strictly grounded in live, allow-listed hardware tool outputs.
          </p>
        </div>
        {messages.length > 0 && (
          <button
            type="button"
            onClick={() => void onReset()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 transition hover:bg-slate-800"
          >
            <Trash2 className="h-3.5 w-3.5" />
            New Session
          </button>
        )}
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-5">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <div className="mb-3 rounded-2xl bg-cyan-500/10 p-3 text-cyan-400 ring-1 ring-cyan-500/20">
              <Bot className="h-7 w-7" />
            </div>
            <h3 className="text-base font-medium text-slate-200">
              Ask about your Linux laptop hardware
            </h3>
            <p className="mt-1 max-w-md text-xs text-slate-400">
              The assistant selects predefined read-only inspection tools and never fabricates
              missing specifications.
            </p>
            <div className="mt-6 flex max-w-2xl flex-wrap justify-center gap-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void onSend(q)}
                  className="rounded-full border border-slate-700/80 bg-slate-800/70 px-3.5 py-1.5 text-xs text-slate-300 transition hover:border-cyan-500/50 hover:text-cyan-200"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.role === 'assistant' && (
                <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-cyan-500/15 text-cyan-400">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-3xl rounded-xl px-4 py-3 text-sm ${
                  msg.role === 'user'
                    ? 'bg-cyan-600/25 text-slate-100 ring-1 ring-cyan-500/30'
                    : 'border border-slate-800 bg-slate-950/70 text-slate-200'
                }`}
              >
                <div className="whitespace-pre-wrap leading-relaxed">{msg.content}</div>

                {msg.role === 'assistant' && msg.tool_calls && msg.tool_calls.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-800/80 pt-2.5">
                    {msg.tool_calls.map((tc, idx) => (
                      <ToolExecutionBadge key={`${tc.tool_name}-${idx}`} record={tc} />
                    ))}
                  </div>
                )}

                {msg.role === 'assistant' && (
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>{msg.model_used || 'local-llm'}</span>
                    <button
                      type="button"
                      onClick={() => void handleCopy(msg.id, msg.content)}
                      className="inline-flex items-center gap-1 text-slate-400 hover:text-slate-200"
                    >
                      {copiedId === msg.id ? (
                        <>
                          <Check className="h-3 w-3 text-emerald-400" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" /> Copy
                        </>
                      )}
                    </button>
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-slate-300">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))
        )}

        {sending && (
          <div className="flex items-center gap-2 text-xs text-cyan-400">
            <span className="h-2 w-2 animate-ping rounded-full bg-cyan-400" />
            Inspecting hardware tools and generating grounded answer...
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} className="border-t border-slate-800 p-4">
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a hardware question (e.g., Can I upgrade my RAM?)"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-cyan-500 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Ask
          </button>
        </div>
      </form>
    </div>
  );
}
