import { useState } from 'react';
import { Sidebar, type NavTab } from './components/Sidebar';
import { useChat } from './hooks/useChat';
import { useHardware } from './hooks/useHardware';
import { ChatPage } from './pages/ChatPage';
import { DashboardPage } from './pages/DashboardPage';
import { HardwareDetailsPage } from './pages/HardwareDetailsPage';

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const { overview, capabilities, loading, refreshing, error, refresh } = useHardware();
  const { messages, sending, error: chatError, sendMessage, resetChat } = useChat();

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100 lg:flex-row">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        capabilities={capabilities}
        refreshing={refreshing}
        onRefresh={() => void refresh()}
      />

      <main className="flex-1 p-4 sm:p-6 lg:p-8">
        <div className="mx-auto max-w-6xl">
          {activeTab === 'dashboard' && (
            <DashboardPage
              overview={overview}
              capabilities={capabilities}
              loading={loading}
              error={error}
            />
          )}
          {activeTab === 'chat' && (
            <ChatPage
              messages={messages}
              sending={sending}
              error={chatError}
              onSend={sendMessage}
              onReset={resetChat}
            />
          )}
          {activeTab === 'details' && (
            <HardwareDetailsPage overview={overview} loading={loading} />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
