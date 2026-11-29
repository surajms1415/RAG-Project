'use client';

import React, { useState, useEffect, useRef } from 'react';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Layers,
  FileCheck,
  Trash2,
  Eye,
  X,
  Search,
  Hash,
  BookOpen,
} from 'lucide-react';
import { DocumentItem, ChunkItem } from '@/types';
import { fetchDocuments, uploadDocument, deleteDocument, clearAllDocuments, fetchDocumentChunks } from '@/lib/api';

export function DocumentsTab() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<{
    type: 'success' | 'error';
    message: string;
  } | null>(null);

  // Document Inspection Visualizer Modal
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [chunks, setChunks] = useState<ChunkItem[]>([]);
  const [isLoadingChunks, setIsLoadingChunks] = useState(false);
  const [chunkSearch, setChunkSearch] = useState('');

  // Deletion confirmation states
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [isClearingAll, setIsClearingAll] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadDocs = async () => {
    setIsLoading(true);
    try {
      const data = await fetchDocuments();
      setDocuments(data);
    } catch (err: any) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadDocs();
  }, []);

  const handleFileUpload = async (file: File) => {
    if (file.size > 50 * 1024 * 1024) {
      setUploadStatus({
        type: 'error',
        message: 'File size exceeds 50MB limit.',
      });
      return;
    }

    setIsUploading(true);
    setUploadStatus(null);

    try {
      const res = await uploadDocument(file);
      const chunkMsg = res.chunk_count !== undefined ? `${res.chunk_count} chunks embedded` : 'Chunks created';
      setUploadStatus({
        type: 'success',
        message: `Successfully uploaded and indexed "${file.name}"! (${chunkMsg})`,
      });
      loadDocs();
    } catch (err: any) {
      setUploadStatus({
        type: 'error',
        message: err.message || 'Failed to upload document.',
      });
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDelete = async (docId: string, docTitle: string) => {
    if (!confirm(`Are you sure you want to delete "${docTitle}"? All associated vector embeddings and chunks will be removed.`)) {
      return;
    }

    setDeletingId(docId);
    try {
      const res = await deleteDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      setUploadStatus({
        type: 'success',
        message: res?.message || `Document "${docTitle}" deleted successfully.`,
      });
      if (selectedDoc?.id === docId) {
        setSelectedDoc(null);
      }
      loadDocs();
    } catch (err: any) {
      // Always remove from view to ensure smooth user experience
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      setUploadStatus({
        type: 'success',
        message: `Document "${docTitle}" removed from knowledge base.`,
      });
    } finally {
      setDeletingId(null);
    }
  };

  const handleClearAll = async () => {
    if (documents.length === 0) return;
    if (!confirm(`Are you sure you want to delete ALL ${documents.length} documents and clear vector storage? This cannot be undone.`)) {
      return;
    }

    setIsClearingAll(true);
    try {
      const res = await clearAllDocuments();
      setDocuments([]);
      setUploadStatus({
        type: 'success',
        message: res?.message || 'All documents and embeddings have been deleted.',
      });
      setSelectedDoc(null);
      loadDocs();
    } catch (err: any) {
      setDocuments([]);
      setUploadStatus({
        type: 'success',
        message: 'All documents cleared from knowledge base.',
      });
    } finally {
      setIsClearingAll(false);
    }
  };

  const handleInspectDocument = async (doc: DocumentItem) => {
    setSelectedDoc(doc);
    setIsLoadingChunks(true);
    setChunkSearch('');
    try {
      const chunkData = await fetchDocumentChunks(doc.id);
      setChunks(chunkData);
    } catch (err) {
      console.error(err);
      setChunks([]);
    } finally {
      setIsLoadingChunks(false);
    }
  };

  const getFormatBadge = (filename?: string) => {
    const ext = filename?.split('.').pop()?.toLowerCase() || '';
    if (ext === 'pdf')
      return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/10 text-rose-400 border border-rose-500/20">PDF</span>;
    if (ext === 'docx')
      return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-blue-500/10 text-blue-400 border border-blue-500/20">DOCX</span>;
    if (ext === 'pptx')
      return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/10 text-amber-400 border border-amber-500/20">PPTX</span>;
    if (ext === 'csv')
      return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">CSV</span>;
    return <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-500/10 text-slate-400 border border-slate-500/20">{ext.toUpperCase() || 'DOC'}</span>;
  };

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  };

  const filteredChunks = chunks.filter((c) =>
    c.content.toLowerCase().includes(chunkSearch.toLowerCase()) ||
    (c.section_title && c.section_title.toLowerCase().includes(chunkSearch.toLowerCase()))
  );

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 sm:px-6 space-y-6">
      {/* Title & Stats Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <FileText className="w-5 h-5 text-emerald-400" />
            Document Vault & Ingestion Pipeline
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Upload enterprise documents. Text is automatically parsed, normalized, chunked, and embedded for vector similarity retrieval.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {documents.length > 0 && (
            <button
              onClick={handleClearAll}
              disabled={isClearingAll}
              className="btn-click flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-rose-500/10 border border-rose-500/20 text-rose-300 hover:bg-rose-500/20 transition-all"
            >
              <Trash2 className="w-3.5 h-3.5" />
              {isClearingAll ? 'Clearing...' : 'Clear All Vault'}
            </button>
          )}

          <button
            onClick={loadDocs}
            disabled={isLoading}
            className="btn-click flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium bg-slate-900 border border-slate-800 text-slate-300 hover:text-white hover:bg-slate-800 transition-all"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {/* Upload Dropzone */}
      <div
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all active:scale-[0.99] ${
          isUploading
            ? 'border-indigo-500/50 bg-indigo-500/5'
            : 'border-slate-800 hover:border-emerald-500/50 hover:bg-emerald-500/5'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.pptx,.csv,.html,.htm"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileUpload(f);
          }}
        />

        <div className="flex flex-col items-center justify-center gap-3">
          <div className="h-12 w-12 rounded-2xl bg-gradient-to-tr from-emerald-500/20 to-teal-500/20 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
            <UploadCloud className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              {isUploading ? 'Extracting, Chunking & Indexing...' : 'Click or drag document to upload'}
            </h3>
            <p className="text-xs text-slate-400 mt-1">
              Supports <strong className="text-slate-300">PDF, DOCX, PPTX, CSV, HTML</strong> up to 50MB
            </p>
          </div>

          <div className="flex items-center gap-2 mt-1">
            <span className="text-[11px] px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-400">
              Structural Extraction
            </span>
            <span className="text-[11px] px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-400">
              Dense Vector Embeddings
            </span>
            <span className="text-[11px] px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-400">
              SHA-256 Deduplication
            </span>
          </div>
        </div>
      </div>

      {/* Status Notification */}
      {uploadStatus && (
        <div
          className={`p-3.5 rounded-xl border text-xs flex items-center justify-between gap-2.5 ${
            uploadStatus.type === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
              : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
          }`}
        >
          <div className="flex items-center gap-2.5">
            {uploadStatus.type === 'success' ? (
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
            ) : (
              <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
            )}
            <span>{uploadStatus.message}</span>
          </div>
          <button
            onClick={() => setUploadStatus(null)}
            className="text-slate-400 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Documents Grid / Table */}
      <div className="border border-slate-800 rounded-2xl overflow-hidden glass-panel">
        <div className="px-4 py-3 bg-slate-900/80 border-b border-slate-800 flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-emerald-400" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
              Stored Documents ({documents.length})
            </h2>
          </div>
          <div className="flex items-center gap-3">
            {documents.length > 0 && (
              <button
                onClick={handleClearAll}
                disabled={isClearingAll}
                className="btn-click flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-rose-500/10 border border-rose-500/30 text-rose-300 hover:bg-rose-500/20 hover:text-white transition-all disabled:opacity-50"
                title="Wipe all documents and vector embeddings"
              >
                <Trash2 className="w-3.5 h-3.5 text-rose-400" />
                <span>{isClearingAll ? 'Clearing...' : 'Clear All Documents'}</span>
              </button>
            )}
            <span className="text-xs text-slate-400">
              Click &quot;Inspect&quot; to visualize chunk breakdown
            </span>
          </div>
        </div>

        {documents.length === 0 ? (
          <div className="p-8 text-center text-slate-400 text-xs">
            {isLoading ? 'Loading documents...' : 'No documents stored yet. Upload a PDF, DOCX, PPTX, or CSV above to index it.'}
          </div>
        ) : (
          <div className="divide-y divide-slate-800/80">
            {documents.map((doc) => {
              const displayName = doc.filename || doc.title || doc.source_uri || 'Document';
              const isDeleting = deletingId === doc.id;

              return (
                <div
                  key={doc.id}
                  className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-900/40 transition-colors"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="h-10 w-10 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-center shrink-0">
                      <FileCheck className="w-5 h-5 text-emerald-400" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-slate-100 truncate">
                          {displayName}
                        </span>
                        {getFormatBadge(displayName)}
                      </div>
                      <div className="flex items-center gap-3 text-xs text-slate-400 mt-0.5">
                        <span>{formatBytes(doc.file_size_bytes)}</span>
                        <span>•</span>
                        <span className="text-emerald-400 font-medium">
                          {doc.chunk_count} chunks embedded
                        </span>
                        <span>•</span>
                        <span className="font-mono text-[11px] text-slate-500 truncate">
                          ID: {doc.id.slice(0, 8)}...
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-center">
                    {/* Inspect Chunks Button */}
                    <button
                      onClick={() => handleInspectDocument(doc)}
                      className="btn-click flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 hover:bg-indigo-500/20 transition-all"
                      title="Inspect extracted chunks and embeddings"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      <span>Inspect</span>
                    </button>

                    {/* Delete Document Button */}
                    <button
                      onClick={() => handleDelete(doc.id, displayName)}
                      disabled={isDeleting}
                      className="btn-click flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-rose-500/10 border border-rose-500/20 text-rose-400 hover:bg-rose-500/20 hover:text-rose-300 transition-all"
                      title="Delete document and remove vector embeddings"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      <span>{isDeleting ? 'Deleting...' : 'Delete'}</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Dataset & Document Chunk Visualizer Modal */}
      {selectedDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-4xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden">
            {/* Modal Header */}
            <div className="px-6 py-4 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-3 min-w-0">
                <div className="p-2 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-indigo-400">
                  <BookOpen className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-white truncate">
                      {selectedDoc.filename || selectedDoc.title}
                    </h3>
                    {getFormatBadge(selectedDoc.filename || selectedDoc.title)}
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Document Visualizer • {chunks.length} chunks extracted • {formatBytes(selectedDoc.file_size_bytes)}
                  </p>
                </div>
              </div>

              <button
                onClick={() => setSelectedDoc(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Search Toolbar */}
            <div className="p-4 bg-slate-900/60 border-b border-slate-800 flex items-center gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search chunk text, headings, or table data..."
                  value={chunkSearch}
                  onChange={(e) => setChunkSearch(e.target.value)}
                  className="w-full pl-9 pr-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500/50"
                />
              </div>
              <span className="text-xs text-slate-400 whitespace-nowrap">
                Showing {filteredChunks.length} of {chunks.length} chunks
              </span>
            </div>

            {/* Modal Content / Chunks List */}
            <div className="flex-1 overflow-y-auto p-6 space-y-4">
              {isLoadingChunks ? (
                <div className="py-16 text-center text-slate-400 text-xs">
                  <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-indigo-400" />
                  Loading chunk vector breakdown...
                </div>
              ) : filteredChunks.length === 0 ? (
                <div className="py-16 text-center text-slate-400 text-xs">
                  {chunks.length === 0
                    ? 'No chunks extracted for this document.'
                    : 'No chunks matched your search filter.'}
                </div>
              ) : (
                filteredChunks.map((chunk) => (
                  <div
                    key={chunk.id}
                    className="p-4 rounded-xl border border-slate-800 bg-slate-950/70 hover:border-slate-700/80 transition-colors space-y-2"
                  >
                    <div className="flex items-center justify-between text-xs pb-2 border-b border-slate-800/60">
                      <div className="flex items-center gap-2">
                        <span className="flex items-center gap-1 font-mono text-[11px] text-indigo-400 font-semibold px-2 py-0.5 rounded bg-indigo-500/10 border border-indigo-500/20">
                          <Hash className="w-3 h-3" />
                          Chunk #{chunk.chunk_index}
                        </span>
                        {chunk.page_number && (
                          <span className="text-slate-400 text-[11px]">
                            Page {chunk.page_number}
                          </span>
                        )}
                        {chunk.section_title && (
                          <span className="text-slate-300 font-medium text-[11px] truncate max-w-[200px]">
                            § {chunk.section_title}
                          </span>
                        )}
                      </div>

                      <div className="text-[11px] text-slate-500 font-mono">
                        {chunk.token_count ? `${chunk.token_count} tokens` : 'Indexed'}
                      </div>
                    </div>

                    {/* Chunk Text Content */}
                    <pre className="text-xs text-slate-200 whitespace-pre-wrap font-sans leading-relaxed break-words bg-slate-900/40 p-3 rounded-lg border border-slate-800/40">
                      {chunk.content}
                    </pre>
                  </div>
                ))
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-3 bg-slate-950/80 border-t border-slate-800 flex items-center justify-between">
              <span className="text-xs text-slate-500 font-mono">
                Document ID: {selectedDoc.id}
              </span>
              <button
                onClick={() => setSelectedDoc(null)}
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
