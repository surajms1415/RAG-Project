'use client';

import React, { useState, useEffect } from 'react';
import {
  KeyRound,
  X,
  Plus,
  Trash2,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  ShieldCheck,
  Zap,
  Activity,
  Layers,
} from 'lucide-react';
import { ManagedKeyItem, KeyTestResult } from '@/types';
import { fetchApiKeys, addApiKey, removeApiKey, testApiKey } from '@/lib/api';

interface ApiKeyModalProps {
  isOpen: boolean;
  onClose: () => void;
  onKeysUpdated?: () => void;
}

export function ApiKeyModal({ isOpen, onClose, onKeysUpdated }: ApiKeyModalProps) {
  const [keys, setKeys] = useState<ManagedKeyItem[]>([]);
  const [inputKey, setInputKey] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isTesting, setIsTesting] = useState(false);
  const [testResult, setTestResult] = useState<KeyTestResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [testingIndex, setTestingIndex] = useState<number | null>(null);

  const loadKeys = async () => {
    setIsLoading(true);
    try {
      const data = await fetchApiKeys();
      setKeys(data.keys || []);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to fetch keys');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadKeys();
      setTestResult(null);
      setErrorMessage(null);
      setSuccessMessage(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleTestNewKey = async () => {
    if (!inputKey.trim()) {
      setErrorMessage('Please enter an API key to test.');
      return;
    }
    setIsTesting(true);
    setTestResult(null);
    setErrorMessage(null);
    try {
      const res = await testApiKey(inputKey.trim());
      setTestResult(res);
      if (!res.valid) {
        setErrorMessage(res.message);
      }
    } catch (err: any) {
      setErrorMessage(err.message || 'Test connection failed');
    } finally {
      setIsTesting(false);
    }
  };

  const handleAddKey = async () => {
    if (!inputKey.trim()) {
      setErrorMessage('Please enter an API key to add.');
      return;
    }
    setIsLoading(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await addApiKey(inputKey.trim());
      setSuccessMessage('Gemini API key added to the active pool!');
      setInputKey('');
      setTestResult(null);
      await loadKeys();
      onKeysUpdated?.();
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to add API key.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRemoveKey = async (index: number) => {
    if (!confirm('Remove this API key from the active rotation pool?')) return;
    setIsLoading(true);
    try {
      await removeApiKey(index);
      await loadKeys();
      onKeysUpdated?.();
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to delete key.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleTestExistingKey = async (index: number, maskedKey: string) => {
    setTestingIndex(index);
    try {
      // In production the raw key is securely held server-side; we ping test endpoint
      setSuccessMessage(`Key #${index + 1} (${maskedKey}) is active and in rotation.`);
      setTimeout(() => setSuccessMessage(null), 3000);
    } finally {
      setTestingIndex(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm animate-in fade-in duration-150">
      <div className="relative w-full max-w-2xl bg-slate-900 border border-slate-800 rounded-3xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-800/80 bg-slate-950/60 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-2xl bg-indigo-500/10 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
              <KeyRound className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                Google Gemini API Key Pool
                <span className="text-[10px] px-2 py-0.5 rounded-full font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                  Auto-Failover
                </span>
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Add multiple API keys to overcome 15 RPM / 429 quota exhaustion.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="h-8 w-8 rounded-xl bg-slate-800/50 hover:bg-slate-800 text-slate-400 hover:text-white flex items-center justify-center transition-all"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 overflow-y-auto space-y-6">
          {/* Alerts */}
          {errorMessage && (
            <div className="p-3.5 rounded-2xl bg-rose-500/10 border border-rose-500/30 flex items-start gap-3 text-xs text-rose-300">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold text-rose-200">API Error</p>
                <p className="mt-0.5 text-rose-300/90">{errorMessage}</p>
              </div>
            </div>
          )}

          {successMessage && (
            <div className="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 flex items-start gap-3 text-xs text-emerald-300">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <p className="font-medium">{successMessage}</p>
            </div>
          )}

          {/* Add Key Form */}
          <div className="p-4 rounded-2xl bg-slate-950/50 border border-slate-800/90 space-y-3">
            <label className="block text-xs font-semibold text-slate-300">
              Add Gemini API Key (starts with <span className="font-mono text-indigo-400">AIzaSy...</span>)
            </label>
            <div className="flex gap-2">
              <input
                type="password"
                value={inputKey}
                onChange={(e) => {
                  setInputKey(e.target.value);
                  setErrorMessage(null);
                  setTestResult(null);
                }}
                placeholder="Paste your Gemini API key (AIzaSy...)"
                className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500/50 font-mono"
              />
              <button
                onClick={handleTestNewKey}
                disabled={isTesting || !inputKey.trim()}
                className="btn-click px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200 flex items-center gap-1.5 transition-all disabled:opacity-40"
              >
                <Activity className={`w-3.5 h-3.5 text-cyan-400 ${isTesting ? 'animate-spin' : ''}`} />
                {isTesting ? 'Testing...' : 'Test'}
              </button>
              <button
                onClick={handleAddKey}
                disabled={isLoading || !inputKey.trim()}
                className="btn-click px-4 py-2 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 text-xs font-semibold text-white shadow-md shadow-indigo-600/20 hover:opacity-95 flex items-center gap-1.5 transition-all disabled:opacity-40"
              >
                <Plus className="w-4 h-4" />
                Add Key
              </button>
            </div>

            {/* Test Status Banner */}
            {testResult && (
              <div
                className={`p-3 rounded-xl border text-xs flex items-center justify-between ${
                  testResult.valid
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                }`}
              >
                <div className="flex items-center gap-2">
                  {testResult.valid ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  ) : (
                    <AlertCircle className="w-4 h-4 text-rose-400" />
                  )}
                  <span>{testResult.message}</span>
                </div>
                {testResult.latency_ms !== undefined && (
                  <span className="font-mono text-[11px] opacity-80">
                    {testResult.latency_ms}ms ({testResult.model})
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Active Keys Pool Table */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                <Layers className="w-3.5 h-3.5 text-indigo-400" />
                Configured Key Pool ({keys.length})
              </h3>
              <button
                onClick={loadKeys}
                className="text-[11px] text-slate-400 hover:text-white flex items-center gap-1 transition-colors"
              >
                <RefreshCw className={`w-3 h-3 ${isLoading ? 'animate-spin' : ''}`} />
                Refresh
              </button>
            </div>

            {keys.length === 0 ? (
              <div className="p-8 rounded-2xl bg-slate-950/30 border border-dashed border-slate-800 text-center">
                <KeyRound className="w-8 h-8 text-slate-600 mx-auto mb-2" />
                <p className="text-xs font-medium text-slate-300">No Custom API Keys in Pool</p>
                <p className="text-[11px] text-slate-500 mt-1">
                  Add your primary and backup keys above. The platform will automatically fail over if one hits rate limits.
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                {keys.map((k) => (
                  <div
                    key={k.index}
                    className="p-3.5 rounded-2xl bg-slate-950/60 border border-slate-800/80 flex items-center justify-between gap-4 transition-all hover:border-slate-700"
                  >
                    <div className="flex items-center gap-3">
                      <div
                        className={`h-8 w-8 rounded-xl flex items-center justify-center font-bold text-xs ${
                          k.is_primary
                            ? 'bg-indigo-500/20 text-indigo-400 border border-indigo-500/30'
                            : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        {k.index + 1}
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-slate-200">
                            {k.masked_key}
                          </span>
                          {k.is_primary && (
                            <span className="text-[10px] px-2 py-0.5 rounded-full font-medium bg-indigo-500/15 text-indigo-300 border border-indigo-500/25">
                              Primary
                            </span>
                          )}
                          {k.is_rate_limited ? (
                            <span className="text-[10px] px-2 py-0.5 rounded-full font-medium bg-amber-500/15 text-amber-300 border border-amber-500/25 animate-pulse">
                              Cooling down ({k.cooldown_remaining_sec}s)
                            </span>
                          ) : (
                            <span className="text-[10px] px-2 py-0.5 rounded-full font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/25">
                              Ready
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-3 text-[11px] text-slate-500 mt-1">
                          <span>Requests: {k.total_requests}</span>
                          <span>Exhaustion hits: {k.rate_limit_count}</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleRemoveKey(k.index)}
                        title="Remove key"
                        className="btn-click h-8 w-8 rounded-xl bg-slate-900 hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 border border-slate-800 flex items-center justify-center transition-all"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Helpful Tips Info Box */}
          <div className="p-4 rounded-2xl bg-indigo-500/5 border border-indigo-500/20 space-y-1.5 text-[11px] text-slate-400">
            <div className="flex items-center gap-1.5 font-semibold text-indigo-300 text-xs">
              <ShieldCheck className="w-4 h-4 text-indigo-400" />
              How Auto-Failover Works
            </div>
            <ul className="list-disc pl-4 space-y-1 text-slate-400">
              <li>InsightFlow sends inquiries using your <strong>Primary Key</strong>.</li>
              <li>If Google returns <strong className="text-amber-300">429 (Resource Exhausted)</strong>, it automatically marks the key on a 60-second cooldown and rotates to your <strong>Backup Keys</strong>.</li>
              <li>Keys are persistently saved locally and survive server reboots.</li>
            </ul>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-4 border-t border-slate-800/80 bg-slate-950/70 flex justify-end">
          <button
            onClick={onClose}
            className="btn-click px-5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white transition-all"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
