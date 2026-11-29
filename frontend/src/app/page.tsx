'use client';

import React, { useState, useEffect } from 'react';
import { Header } from '@/components/Header';
import { ChatTab } from '@/components/ChatTab';
import { DocumentsTab } from '@/components/DocumentsTab';
import { AnalyticsTab } from '@/components/AnalyticsTab';
import { AutomationTab } from '@/components/AutomationTab';
import { ApiKeyModal } from '@/components/ApiKeyModal';
import { SystemHealth } from '@/types';
import { fetchHealth, fetchApiKeys } from '@/lib/api';

export default function Home() {
  const [activeTab, setActiveTab] = useState<'chat' | 'documents' | 'analytics' | 'automation'>('chat');
  const [isApiKeyModalOpen, setIsApiKeyModalOpen] = useState(false);
  const [activeKeysCount, setActiveKeysCount] = useState(0);
  const [health, setHealth] = useState<SystemHealth>({
    status: 'checking',
    database: 'checking...',
  });

  const checkHealth = async () => {
    const res = await fetchHealth();
    setHealth(res);
  };

  const loadKeysCount = async () => {
    try {
      const data = await fetchApiKeys();
      setActiveKeysCount(data.total_keys || 0);
    } catch {
      setActiveKeysCount(0);
    }
  };

  useEffect(() => {
    checkHealth();
    loadKeysCount();
    const interval = setInterval(checkHealth, 30000); // Check every 30s
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="min-h-screen flex flex-col bg-[#090d16] text-slate-100">
      {/* Top Header */}
      <Header
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        health={health}
        onOpenApiKeyModal={() => setIsApiKeyModalOpen(true)}
        activeKeysCount={activeKeysCount}
      />

      {/* Main Content Area */}
      <main className="flex-1">
        {activeTab === 'chat' && <ChatTab />}
        {activeTab === 'documents' && <DocumentsTab />}
        {activeTab === 'analytics' && <AnalyticsTab />}
        {activeTab === 'automation' && <AutomationTab />}
      </main>

      {/* Gemini API Key Management Modal */}
      <ApiKeyModal
        isOpen={isApiKeyModalOpen}
        onClose={() => setIsApiKeyModalOpen(false)}
        onKeysUpdated={loadKeysCount}
      />
    </div>
  );
}
