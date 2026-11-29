'use client';

import React, { useState, useEffect } from 'react';
import {
  Database,
  Code,
  ShieldCheck,
  Play,
  Clock,
  Sparkles,
  Table,
  Check,
  Copy,
  AlertTriangle,
  Layers,
  Eye,
  X,
  Search,
  RefreshCw,
  FileSpreadsheet,
  FileText,
  BarChart3,
  PieChart,
  TrendingUp,
  Sliders,
  ArrowUpRight,
  Award,
  Zap,
  ChevronRight,
  Filter,
} from 'lucide-react';
import { AnalyticsResult, TablePreviewResult, DocumentItem } from '@/types';
import { askAnalyticsQuery, askUnifiedQuery, fetchTablePreview, fetchDocuments } from '@/lib/api';

const SAMPLE_QUERIES = [
  'What are our top 3 best-selling products by total revenue?',
  'List all customers and their total spend across completed orders.',
  'How many orders exist in each status (COMPLETED, PENDING, SHIPPED)?',
  'What is the overall average order total?',
];

const APPROVED_TABLES = [
  {
    name: 'customers',
    desc: 'Customer accounts, company names, emails, and tiers',
  },
  {
    name: 'products',
    desc: 'Product catalog, SKU, unit prices, and categories',
  },
  {
    name: 'orders',
    desc: 'Sales orders, customer references, dates, and statuses',
  },
  {
    name: 'order_items',
    desc: 'Line items, quantities, unit prices, and line totals',
  },
];

const QUICK_VIS_INSTRUCTIONS = [
  { label: '📊 Revenue by Category', instruction: 'Show revenue breakdown by product category' },
  { label: '👥 Distribution by Gender', instruction: 'Compare sales distribution by gender' },
  { label: '🏆 Top 5 Items by Total Value', instruction: 'Chart top 5 highest value items' },
  { label: '📈 Quantity & Unit Volume', instruction: 'Visualize distribution of quantities and volume' },
];

export function AnalyticsTab() {
  const [question, setQuestion] = useState(SAMPLE_QUERIES[0]);
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<AnalyticsResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedSql, setCopiedSql] = useState(false);

  // Document/Dataset Selection State
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('relational_db');

  // Visualization View States
  const [activeViewTab, setActiveViewTab] = useState<'visual_charts' | 'table_grid' | 'sql_query'>('visual_charts');
  const [visInstruction, setVisInstruction] = useState<string>('');
  const [appliedVisInstruction, setAppliedVisInstruction] = useState<string>('');

  // Dataset Visualizer Modal State
  const [activePreviewTable, setActivePreviewTable] = useState<string | null>(null);
  const [tablePreviewData, setTablePreviewData] = useState<TablePreviewResult | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [previewSearch, setPreviewSearch] = useState('');
  const [modalViewMode, setModalViewMode] = useState<'table' | 'visual_chart'>('table');

  const loadDocuments = async () => {
    try {
      const docs = await fetchDocuments();
      setDocuments(docs || []);
    } catch {
      setDocuments([]);
    }
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  const handleExecute = async (q?: string) => {
    const targetQ = q || question;
    if (!targetQ.trim() || isLoading) return;

    setIsLoading(true);
    setError(null);

    try {
      if (selectedDocId === 'relational_db') {
        const data = await askAnalyticsQuery(targetQ);
        setResult(data);
      } else {
        // Query scoped specifically to selected uploaded document / dataset
        const unifiedRes = await askUnifiedQuery(targetQ, {
          documentId: selectedDocId,
          route: 'document_rag',
        });
        const rows = unifiedRes.data || unifiedRes.structured_data || [];
        setResult({
          question: targetQ,
          explanation: unifiedRes.final_answer || unifiedRes.answer || 'Query completed.',
          sql_query: unifiedRes.generated_sql || unifiedRes.sql_query || '-- Document Retrieval Query',
          generated_sql: unifiedRes.generated_sql || unifiedRes.sql_query,
          row_count: rows.length,
          columns: rows.length > 0 ? Object.keys(rows[0]) : [],
          rows: rows,
          data: rows,
          execution_time_ms: 0,
        });
      }
      setActiveViewTab('visual_charts');
    } catch (err: any) {
      setError(err.message || 'Analytics query execution failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleOpenTablePreview = async (tableName: string) => {
    setActivePreviewTable(tableName);
    setIsLoadingPreview(true);
    setPreviewSearch('');
    try {
      const data = await fetchTablePreview(tableName);
      setTablePreviewData(data);
    } catch (err: any) {
      console.error(err);
      setTablePreviewData(null);
    } finally {
      setIsLoadingPreview(false);
    }
  };

  const copySql = (sql: string) => {
    navigator.clipboard.writeText(sql);
    setCopiedSql(true);
    setTimeout(() => setCopiedSql(false), 2000);
  };

  const rows = result?.data || result?.rows || [];
  const columns = result?.columns || (rows.length > 0 ? Object.keys(rows[0]) : []);
  const sql = result?.generated_sql || result?.sql_query;

  // Compute Dynamic Chart Aggregations from Current Rows
  const chartData = computeVisualization(rows, appliedVisInstruction || question);

  // Filtered rows for dataset visualizer modal
  const filteredPreviewRows = (tablePreviewData?.rows || []).filter((r) => {
    if (!previewSearch.trim()) return true;
    const query = previewSearch.toLowerCase();
    return Object.values(r).some((val) =>
      String(val).toLowerCase().includes(query)
    );
  });

  const modalChartData = computeVisualization(tablePreviewData?.rows || [], activePreviewTable || '');

  return (
    <div className="space-y-6">
      {/* Top Banner & Dataset Selector Header */}
      <div className="glass-panel p-5 rounded-2xl border-slate-800 space-y-4">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <Database className="w-5 h-5 text-cyan-400" />
              SQL Studio & Intelligent Analytics Engine
            </h1>
            <p className="text-xs text-slate-400">
              Execute read-only SQL queries across transactional schemas or uploaded datasets with instant interactive visual charts.
            </p>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {/* Visualizer Trigger Button */}
            <button
              onClick={() => handleOpenTablePreview(selectedDocId === 'relational_db' ? 'customers' : (documents.find(d => d.id === selectedDocId)?.title || selectedDocId))}
              className="btn-click flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/30 text-cyan-300 text-xs font-medium transition-all"
            >
              <Eye className="w-3.5 h-3.5" />
              <span>Dataset Visualizer</span>
            </button>
          </div>
        </div>

        {/* Dataset Scope Selector */}
        <div className="pt-2 border-t border-slate-800/80 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-slate-400 font-medium flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-cyan-400" />
              Active Dataset Source:
            </span>
            <select
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className="bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-1 text-slate-200 font-medium text-xs focus:outline-none focus:border-cyan-500/50 cursor-pointer"
            >
              <option value="relational_db">🏢 Production Relational DB (Customers, Orders, Products, Items)</option>
              {documents.map((d) => (
                <option key={d.id} value={d.id}>
                  📄 {d.title || d.filename} ({(d.file_type || 'file').toUpperCase()})
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-2 text-slate-400">
            <span className="text-[11px]">Whitelisted Tables:</span>
            <div className="flex items-center gap-1">
              {APPROVED_TABLES.map((t) => (
                <button
                  key={t.name}
                  onClick={() => handleOpenTablePreview(t.name)}
                  className="px-2 py-0.5 rounded bg-slate-900 border border-slate-800 hover:border-cyan-500/40 text-[10px] font-mono text-cyan-300 hover:text-white transition-colors"
                >
                  {t.name}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Query Input Card */}
      <div className="glass-panel p-5 rounded-2xl border-slate-800 space-y-3">
        <label className="block text-xs font-semibold text-slate-300">
          Natural Language Analytics & Visualization Query
        </label>
        <div className="relative">
          <textarea
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleExecute();
              }
            }}
            placeholder="e.g., What are our top 3 best-selling products by total revenue? Or: Show total sales by customer."
            className="w-full bg-slate-900/90 border border-slate-800 rounded-xl px-4 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500/50 transition-all resize-none"
          />
          <button
            onClick={() => handleExecute()}
            disabled={isLoading || !question.trim()}
            className="btn-click absolute right-2.5 bottom-3.5 px-4 py-1.5 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 text-white font-medium text-xs flex items-center gap-1.5 shadow-lg shadow-cyan-500/20 hover:opacity-95 transition-all disabled:opacity-50"
          >
            {isLoading ? (
              <RefreshCw className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Play className="w-3.5 h-3.5 fill-current" />
            )}
            <span>{isLoading ? 'Executing...' : 'Run Query'}</span>
          </button>
        </div>

        {/* Preset Sample Queries */}
        <div className="flex items-center gap-1.5 flex-wrap pt-1">
          <span className="text-[11px] text-slate-500 flex items-center gap-1 font-medium">
            <Sparkles className="w-3 h-3 text-cyan-400" />
            Recommended:
          </span>
          {SAMPLE_QUERIES.map((sq, idx) => (
            <button
              key={idx}
              onClick={() => {
                setQuestion(sq);
                handleExecute(sq);
              }}
              className="chip-click text-[11px] px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300 hover:text-cyan-300 transition-colors"
            >
              {sq}
            </button>
          ))}
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Query Output Display */}
      {result && (
        <div className="space-y-4">
          {/* Metrics & Safety Banner */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800">
              <span className="text-[11px] text-slate-400">Security Check</span>
              <div className="text-xs font-semibold text-emerald-400 flex items-center gap-1.5 mt-0.5">
                <ShieldCheck className="w-4 h-4" />
                Read-Only Safe
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800">
              <span className="text-[11px] text-slate-400">Records Retrieved</span>
              <div className="text-sm font-semibold text-slate-200 mt-0.5">
                {result.row_count || rows.length} rows
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800">
              <span className="text-[11px] text-slate-400">Execution Latency</span>
              <div className="text-xs font-semibold text-cyan-400 flex items-center gap-1.5 mt-0.5">
                <Clock className="w-3.5 h-3.5" />
                {result.execution_time_ms.toFixed(1)}ms
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800">
              <span className="text-[11px] text-slate-400">Target Schema</span>
              <div className="text-xs font-semibold text-indigo-400 flex items-center gap-1.5 mt-0.5">
                <Layers className="w-3.5 h-3.5" />
                {selectedDocId === 'relational_db' ? 'Relational DB' : 'Document Knowledge'}
              </div>
            </div>
          </div>

          {/* Explanation / Narrative */}
          {result.explanation && (
            <div className="p-3.5 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-xs text-indigo-200 flex items-start gap-2.5">
              <Sparkles className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
              <div>
                <strong className="font-semibold text-indigo-300">Executive Insight: </strong>
                {result.explanation}
              </div>
            </div>
          )}

          {/* Multi-View Mode Switcher */}
          <div className="flex items-center justify-between gap-4 border-b border-slate-800 pb-2">
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setActiveViewTab('visual_charts')}
                className={`btn-click flex items-center gap-2 px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition-all ${
                  activeViewTab === 'visual_charts'
                    ? 'bg-gradient-to-r from-cyan-500/20 to-blue-500/20 border-cyan-500/40 text-cyan-300 shadow-sm'
                    : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                }`}
              >
                <BarChart3 className="w-4 h-4 text-cyan-400" />
                <span>AI Visual Charts & Insights</span>
                {chartData && (
                  <span className="px-1.5 py-0.2 rounded-full bg-cyan-500/20 text-[10px] text-cyan-300">
                    {chartData.items.length}
                  </span>
                )}
              </button>

              <button
                onClick={() => setActiveViewTab('table_grid')}
                className={`btn-click flex items-center gap-2 px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition-all ${
                  activeViewTab === 'table_grid'
                    ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300'
                    : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                }`}
              >
                <Table className="w-4 h-4" />
                <span>Relational Data Grid</span>
                <span className="px-1.5 py-0.2 rounded-full bg-slate-800 text-[10px] text-slate-400">
                  {rows.length}
                </span>
              </button>

              {sql && (
                <button
                  onClick={() => setActiveViewTab('sql_query')}
                  className={`btn-click flex items-center gap-2 px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition-all ${
                    activeViewTab === 'sql_query'
                      ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300'
                      : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Code className="w-4 h-4" />
                  <span>Generated SQL</span>
                </button>
              )}
            </div>
          </div>

          {/* VIEW 1: DYNAMIC AI VISUAL CHARTS & INSIGHTS */}
          {activeViewTab === 'visual_charts' && (
            <div className="space-y-4">
              {/* Natural Language Visualization Instruction Interface */}
              <div className="glass-panel p-4 rounded-2xl border-slate-800 space-y-3 bg-gradient-to-r from-slate-900/90 to-slate-950">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-200 flex items-center gap-2">
                    <Sliders className="w-4 h-4 text-amber-400" />
                    Instruct AI Visualization Engine
                  </span>
                  <span className="text-[11px] text-slate-500">
                    Customize dimensions, metrics, or comparison segments
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <div className="relative flex-1">
                    <input
                      type="text"
                      value={visInstruction}
                      onChange={(e) => setVisInstruction(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault();
                          setAppliedVisInstruction(visInstruction);
                        }
                      }}
                      placeholder="e.g. 'Bar chart of revenue by category', 'Compare male vs female orders', 'Show top customers by value'..."
                      className="w-full bg-slate-900 border border-slate-800 rounded-xl px-3.5 py-2 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-amber-500/50"
                    />
                  </div>
                  <button
                    onClick={() => setAppliedVisInstruction(visInstruction)}
                    className="btn-click px-4 py-2 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-300 font-medium text-xs flex items-center gap-1.5 transition-all"
                  >
                    <Zap className="w-3.5 h-3.5" />
                    <span>Generate Chart</span>
                  </button>
                </div>

                {/* Quick Presets */}
                <div className="flex items-center gap-1.5 flex-wrap pt-1">
                  <span className="text-[10px] text-slate-500 uppercase tracking-wider font-semibold">
                    Quick Presets:
                  </span>
                  {QUICK_VIS_INSTRUCTIONS.map((preset, idx) => (
                    <button
                      key={idx}
                      onClick={() => {
                        setVisInstruction(preset.instruction);
                        setAppliedVisInstruction(preset.instruction);
                      }}
                      className="chip-click text-[10px] px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800/80 text-slate-300 hover:text-amber-300 transition-colors"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Rendered Chart Visuals */}
              {chartData && chartData.items.length > 0 ? (
                <div className="glass-panel p-5 rounded-2xl border-slate-800 space-y-6">
                  {/* Top KPI Cards */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-800/90">
                      <span className="text-[11px] text-slate-400">Total Aggregated {chartData.metricLabel}</span>
                      <div className="text-base font-bold text-cyan-300 mt-1">
                        {chartData.isCountMetric
                          ? chartData.totalValue.toLocaleString()
                          : `$${chartData.totalValue.toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-800/90">
                      <span className="text-[11px] text-slate-400">Top Performing Segment</span>
                      <div className="text-sm font-bold text-amber-300 mt-1 truncate">
                        {chartData.topSegment ? chartData.topSegment.category : 'N/A'}
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">
                        {chartData.topSegment ? `${chartData.topSegment.percentage.toFixed(1)}% of total` : ''}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-800/90">
                      <span className="text-[11px] text-slate-400">Average per Segment</span>
                      <div className="text-base font-bold text-emerald-300 mt-1">
                        {chartData.isCountMetric
                          ? chartData.avgValue.toFixed(1)
                          : `$${chartData.avgValue.toLocaleString(undefined, { maximumFractionDigits: 1 })}`}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-800/90">
                      <span className="text-[11px] text-slate-400">Segments Visualized</span>
                      <div className="text-base font-bold text-indigo-300 mt-1">
                        {chartData.distinctCount} categories
                      </div>
                    </div>
                  </div>

                  {/* Dynamic Gradient Bar Chart */}
                  <div className="space-y-3">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                        <TrendingUp className="w-4 h-4 text-cyan-400" />
                        Distribution by {chartData.categoryLabel}
                      </span>
                      <span className="text-slate-400 text-[11px]">
                        Metric: <strong className="text-slate-300 font-mono">{chartData.metricLabel}</strong>
                      </span>
                    </div>

                    <div className="space-y-2.5 pt-1">
                      {chartData.items.map((item, idx) => {
                        const gradientColors = [
                          'from-cyan-500 to-blue-600',
                          'from-amber-500 to-orange-600',
                          'from-emerald-500 to-teal-600',
                          'from-purple-500 to-indigo-600',
                          'from-rose-500 to-pink-600',
                        ][idx % 5];

                        return (
                          <div
                            key={idx}
                            className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/70 hover:border-slate-700 transition-all space-y-1.5"
                          >
                            <div className="flex items-center justify-between text-xs">
                              <span className="font-semibold text-slate-200 flex items-center gap-2 truncate">
                                <span className="w-4 h-4 rounded-full bg-slate-800 text-[10px] font-mono text-slate-400 flex items-center justify-center">
                                  {idx + 1}
                                </span>
                                {item.category}
                              </span>
                              <div className="flex items-center gap-2 shrink-0">
                                <span className="font-mono font-bold text-slate-100">
                                  {chartData.isCountMetric
                                    ? item.value.toLocaleString()
                                    : `$${item.value.toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
                                </span>
                                <span className="px-2 py-0.5 rounded-full bg-slate-800 text-[10px] font-mono font-medium text-cyan-300">
                                  {item.percentage.toFixed(1)}%
                                </span>
                              </div>
                            </div>

                            {/* Vibrant glowing gradient progress bar */}
                            <div className="w-full bg-slate-950 rounded-full h-2.5 overflow-hidden p-0.5 border border-slate-800/80">
                              <div
                                className={`h-full rounded-full bg-gradient-to-r ${gradientColors} transition-all duration-700 ease-out`}
                                style={{ width: `${Math.max(item.relativeWidth, 4)}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Proportional Market Share Bar */}
                  <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
                    <span className="text-xs font-semibold text-slate-300 block">
                      Segment Proportion Share
                    </span>
                    <div className="w-full h-4 rounded-lg overflow-hidden flex bg-slate-900">
                      {chartData.items.map((item, idx) => {
                        const bgColors = [
                          'bg-cyan-500',
                          'bg-amber-500',
                          'bg-emerald-500',
                          'bg-purple-500',
                          'bg-rose-500',
                        ][idx % 5];
                        return (
                          <div
                            key={idx}
                            title={`${item.category}: ${item.percentage.toFixed(1)}%`}
                            className={`${bgColors} h-full transition-all`}
                            style={{ width: `${item.percentage}%` }}
                          />
                        );
                      })}
                    </div>

                    <div className="flex items-center gap-3 flex-wrap pt-1 text-[11px] text-slate-400">
                      {chartData.items.map((item, idx) => {
                        const dotColors = [
                          'bg-cyan-500',
                          'bg-amber-500',
                          'bg-emerald-500',
                          'bg-purple-500',
                          'bg-rose-500',
                        ][idx % 5];
                        return (
                          <div key={idx} className="flex items-center gap-1.5">
                            <span className={`w-2 h-2 rounded-full ${dotColors}`} />
                            <span>{item.category} ({item.percentage.toFixed(0)}%)</span>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-12 text-center text-slate-400 text-xs glass-panel rounded-2xl border-slate-800">
                  <BarChart3 className="w-8 h-8 text-slate-600 mx-auto mb-2" />
                  <span>No numerical metrics available to visualize for this query. Try a question involving counts, revenue, or amounts.</span>
                </div>
              )}
            </div>
          )}

          {/* VIEW 2: TABULAR DATA RESULTS */}
          {activeViewTab === 'table_grid' && rows.length > 0 && (
            <div className="rounded-2xl border border-slate-800 bg-slate-950 overflow-hidden">
              <div className="px-4 py-2.5 bg-slate-900/90 border-b border-slate-800 flex items-center gap-2 text-xs font-semibold text-slate-200">
                <Table className="w-4 h-4 text-cyan-400" />
                Tabular Query Output ({rows.length} rows)
              </div>

              <div className="overflow-x-auto max-h-96">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-900 text-slate-300 uppercase tracking-wider font-semibold border-b border-slate-800">
                    <tr>
                      {columns.map((col, idx) => (
                        <th key={idx} className="px-4 py-2.5 whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {rows.map((row, rIdx) => (
                      <tr
                        key={rIdx}
                        className="hover:bg-slate-900/60 transition-colors cursor-default"
                      >
                        {columns.map((col, cIdx) => (
                          <td
                            key={cIdx}
                            className="px-4 py-2.5 whitespace-nowrap text-slate-200 font-mono"
                          >
                            {typeof row[col] === 'number'
                              ? row[col].toLocaleString()
                              : String(row[col] ?? '')}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* VIEW 3: GENERATED SQL QUERY */}
          {activeViewTab === 'sql_query' && sql && (
            <div className="rounded-2xl border border-slate-800 bg-slate-950 overflow-hidden">
              <div className="flex items-center justify-between px-4 py-2.5 bg-slate-900/90 border-b border-slate-800 text-xs">
                <span className="text-slate-300 font-semibold flex items-center gap-2">
                  <Code className="w-4 h-4 text-cyan-400" />
                  Generated Safe SQL Query
                </span>
                <button
                  onClick={() => copySql(sql)}
                  className="btn-click flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] transition-colors"
                >
                  {copiedSql ? (
                    <>
                      <Check className="w-3 h-3 text-emerald-400" />
                      <span>Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3 h-3" />
                      <span>Copy SQL</span>
                    </>
                  )}
                </button>
              </div>

              <div className="p-4 font-mono text-xs text-cyan-300 overflow-x-auto bg-slate-950">
                <code>{sql}</code>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Dataset Inspection Visualizer Modal */}
      {activePreviewTable && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-5xl h-[80vh] flex flex-col shadow-2xl overflow-hidden">
            {/* Modal Header */}
            <div className="px-6 py-4 bg-slate-950 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
                  <FileSpreadsheet className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
                    Dataset Visualizer: <span className="text-cyan-400 font-mono">{activePreviewTable}</span>
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {tablePreviewData
                      ? `Showing sample of ${tablePreviewData.sample_count} of ${tablePreviewData.total_rows} total rows`
                      : 'Loading relational records...'}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                {/* Modal View Mode Toggle */}
                <div className="flex items-center bg-slate-950 rounded-lg p-0.5 border border-slate-800 text-xs">
                  <button
                    onClick={() => setModalViewMode('table')}
                    className={`px-2.5 py-1 rounded-md transition-all ${
                      modalViewMode === 'table' ? 'bg-slate-800 text-white font-medium' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Table Grid
                  </button>
                  <button
                    onClick={() => setModalViewMode('visual_chart')}
                    className={`px-2.5 py-1 rounded-md transition-all ${
                      modalViewMode === 'visual_chart' ? 'bg-cyan-500/20 text-cyan-300 font-medium' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Visual Chart
                  </button>
                </div>

                <button
                  onClick={() => setActivePreviewTable(null)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Table Tabs Toolbar */}
            <div className="px-6 py-2.5 bg-slate-950/40 border-b border-slate-800 flex items-center justify-between gap-4 flex-wrap">
              <div className="flex items-center gap-1.5 flex-wrap">
                {APPROVED_TABLES.map((t) => (
                  <button
                    key={t.name}
                    onClick={() => handleOpenTablePreview(t.name)}
                    className={`btn-click px-3 py-1 rounded-lg text-xs font-medium font-mono border transition-all ${
                      activePreviewTable === t.name
                        ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300'
                        : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {t.name}
                  </button>
                ))}
                {documents.map((d) => {
                  const docKey = d.title || d.filename || d.id;
                  return (
                    <button
                      key={d.id}
                      onClick={() => handleOpenTablePreview(docKey)}
                      className={`btn-click px-3 py-1 rounded-lg text-xs font-medium font-mono border transition-all truncate max-w-[140px] ${
                        activePreviewTable === docKey
                          ? 'bg-indigo-500/20 border-indigo-500/40 text-indigo-300'
                          : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {d.filename || d.title}
                    </button>
                  );
                })}
              </div>

              <div className="relative w-64">
                <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Filter rows..."
                  value={previewSearch}
                  onChange={(e) => setPreviewSearch(e.target.value)}
                  className="w-full pl-8 pr-3 py-1 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-cyan-500/50"
                />
              </div>
            </div>

            {/* Modal Content */}
            <div className="flex-1 overflow-y-auto p-6">
              {isLoadingPreview ? (
                <div className="py-20 text-center text-slate-400 text-xs">
                  <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-cyan-400" />
                  Loading table data from database...
                </div>
              ) : !tablePreviewData || tablePreviewData.rows.length === 0 ? (
                <div className="py-20 text-center text-slate-400 text-xs">
                  No records found in table &quot;{activePreviewTable}&quot;.
                </div>
              ) : modalViewMode === 'visual_chart' && modalChartData ? (
                /* Modal Visual Chart Mode */
                <div className="space-y-4">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-200">
                      Sample Distribution: {modalChartData.categoryLabel}
                    </span>
                    <span className="text-slate-400">
                      Total: <strong className="text-cyan-300">{modalChartData.totalValue.toLocaleString()}</strong>
                    </span>
                  </div>
                  <div className="space-y-2">
                    {modalChartData.items.map((item, idx) => (
                      <div key={idx} className="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-slate-200 truncate">{item.category}</span>
                          <span className="font-mono text-cyan-300 font-bold">{item.value.toLocaleString()} ({item.percentage.toFixed(1)}%)</span>
                        </div>
                        <div className="w-full bg-slate-900 rounded-full h-2 overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-cyan-500 to-blue-500 rounded-full"
                            style={{ width: `${Math.max(item.relativeWidth, 4)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                /* Modal Table Mode */
                <div className="rounded-xl border border-slate-800 overflow-hidden bg-slate-950">
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-slate-900 text-slate-300 uppercase tracking-wider font-semibold border-b border-slate-800">
                        <tr>
                          {tablePreviewData.columns.map((col, idx) => (
                            <th key={idx} className="px-4 py-2.5 whitespace-nowrap">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60">
                        {filteredPreviewRows.map((row, rIdx) => (
                          <tr
                            key={rIdx}
                            className="hover:bg-slate-900/60 transition-colors"
                          >
                            {tablePreviewData.columns.map((col, cIdx) => (
                              <td
                                key={cIdx}
                                className="px-4 py-2 whitespace-nowrap text-slate-200 font-mono"
                              >
                                {typeof row[col] === 'number'
                                  ? row[col].toLocaleString()
                                  : String(row[col] ?? '')}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-3 bg-slate-950/80 border-t border-slate-800 flex items-center justify-between">
              <span className="text-xs text-slate-400">
                {filteredPreviewRows.length} rows displayed
              </span>
              <button
                onClick={() => setActivePreviewTable(null)}
                className="btn-click px-4 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 text-slate-200 hover:bg-slate-700 transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * Intelligent Chart Synthesis Function
 * Inspects returned data rows, dynamically identifies dimensions and metrics,
 * applies user instructions (e.g. "by gender", "by category"), and computes grouped aggregates.
 */
function computeVisualization(rows: any[], instruction?: string) {
  if (!rows || rows.length === 0) return null;

  const firstRow = rows[0];
  const keys = Object.keys(firstRow);
  const instr = (instruction || '').toLowerCase();

  let categoryKey = '';
  let metricKey = '';

  // 1. Check if user instruction specifies any column or alias
  if (instr) {
    if (instr.includes('gender')) {
      categoryKey = keys.find((k) => k.toLowerCase().includes('gender')) || '';
    }
    if (instr.includes('category') || instr.includes('product')) {
      categoryKey = keys.find((k) => k.toLowerCase().includes('category') || k.toLowerCase().includes('product')) || '';
    }
    if (instr.includes('status')) {
      categoryKey = keys.find((k) => k.toLowerCase().includes('status')) || '';
    }
    if (instr.includes('customer')) {
      categoryKey = keys.find((k) => k.toLowerCase().includes('customer') || k.toLowerCase().includes('name')) || '';
    }

    if (instr.includes('revenue') || instr.includes('spend') || instr.includes('sales') || instr.includes('amount')) {
      metricKey = keys.find((k) => {
        const kl = k.toLowerCase();
        return kl.includes('revenue') || kl.includes('amount') || kl.includes('spent') || kl.includes('total');
      }) || '';
    }
    if (instr.includes('quantity') || instr.includes('unit')) {
      metricKey = keys.find((k) => k.toLowerCase().includes('quantity') || k.toLowerCase().includes('unit')) || '';
    }
  }

  // 2. Discover default categorical key (exclude raw IDs)
  if (!categoryKey) {
    categoryKey = keys.find((k) => {
      const kl = k.toLowerCase();
      if (kl.endsWith('_id') || kl === 'id') return false;
      const sample = firstRow[k];
      return typeof sample === 'string' && isNaN(Number(sample));
    }) || keys[0];
  }

  // 3. Discover default metric key
  if (!metricKey) {
    metricKey = keys.find((k) => {
      const kl = k.toLowerCase();
      if (kl.endsWith('_id') || kl === 'id') return false;
      const sample = firstRow[k];
      return typeof sample === 'number' || (!isNaN(Number(sample)) && sample !== '' && sample !== null);
    }) || '';
  }

  const isCountMetric = !metricKey;
  const metricLabel = metricKey
    ? metricKey.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
    : 'Count';
  const categoryLabel = categoryKey
    ? categoryKey.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
    : 'Category';

  // Aggregate values by category
  const aggregates: Record<string, number> = {};
  for (const r of rows) {
    const rawCat = r[categoryKey];
    const cat = rawCat !== undefined && rawCat !== null && String(rawCat).trim() !== ''
      ? String(rawCat).trim()
      : 'Unspecified';
    const val = isCountMetric ? 1 : Number(r[metricKey]) || 0;
    aggregates[cat] = (aggregates[cat] || 0) + val;
  }

  const sortedCategories = Object.entries(aggregates)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10);

  const totalValue = sortedCategories.reduce((sum, item) => sum + item[1], 0);
  const maxValue = sortedCategories.length > 0 ? sortedCategories[0][1] : 1;
  const avgValue = sortedCategories.length > 0 ? totalValue / sortedCategories.length : 0;
  const topSegment = sortedCategories.length > 0
    ? {
        category: sortedCategories[0][0],
        value: sortedCategories[0][1],
        percentage: totalValue > 0 ? (sortedCategories[0][1] / totalValue) * 100 : 0,
      }
    : null;

  return {
    categoryKey,
    metricKey: metricKey || 'count',
    categoryLabel,
    metricLabel,
    isCountMetric,
    items: sortedCategories.map(([category, value]) => ({
      category,
      value,
      percentage: totalValue > 0 ? (value / totalValue) * 100 : 0,
      relativeWidth: maxValue > 0 ? (value / maxValue) * 100 : 0,
    })),
    totalValue,
    maxValue,
    avgValue,
    topSegment,
    distinctCount: Object.keys(aggregates).length,
  };
}
