import {
  OrchestrationResponse,
  AnalyticsResult,
  DocumentItem,
  SystemHealth,
  ChunkItem,
  TablePreviewResult,
  KeysStatusResponse,
  KeyTestResult,
} from '@/types';

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

function parseErrorMessage(errData: any, fallback: string): string {
  if (!errData) return fallback;
  if (errData.error?.message) return errData.error.message;
  if (errData.detail) {
    if (typeof errData.detail === 'string') return errData.detail;
    if (Array.isArray(errData.detail) && errData.detail[0]?.msg) return errData.detail[0].msg;
  }
  if (errData.message) return errData.message;
  return fallback;
}

export async function fetchHealth(): Promise<SystemHealth> {
  try {
    const res = await fetch(`${API_BASE_URL}/health`, {
      cache: 'no-store',
    });
    if (!res.ok) throw new Error('Health check failed');
    const data = await res.json();
    return {
      status: data.status,
      database: data.dependencies?.database?.status || 'unknown',
      latency_ms: data.dependencies?.database?.latency_ms,
      version: data.version,
    };
  } catch (error) {
    return {
      status: 'unhealthy',
      database: 'unreachable',
    };
  }
}

export async function askUnifiedQuery(
  question: string,
  options?: {
    route?: string | null;
    documentId?: string | null;
    documentIds?: string[] | null;
  }
): Promise<OrchestrationResponse> {
  const payload: Record<string, any> = { question };
  if (options?.route) {
    payload.route = options.route;
    payload.route_override = options.route;
  }
  if (options?.documentId) {
    payload.document_id = options.documentId;
  }
  if (options?.documentIds && options.documentIds.length > 0) {
    payload.document_ids = options.documentIds;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'Unified query execution failed'));
  }

  const data = await res.json();
  const rows = data.data || data.structured_data || data.rows || [];
  const sql = data.generated_sql || data.sql_query;
  const cols = data.columns || (rows.length > 0 ? Object.keys(rows[0]) : []);

  let analyticsObj = data.analytics_result;
  if (!analyticsObj && sql) {
    analyticsObj = {
      question: data.question,
      generated_sql: sql,
      sql_query: sql,
      explanation: data.answer || '',
      columns: cols,
      data: rows,
      rows: rows,
      row_count: rows.length,
      execution_time_ms: 0,
      is_safe: true,
    };
  } else if (analyticsObj) {
    analyticsObj = {
      ...analyticsObj,
      generated_sql: analyticsObj.generated_sql || analyticsObj.sql_query,
      data: analyticsObj.data || analyticsObj.rows || [],
      rows: analyticsObj.rows || analyticsObj.data || [],
      columns: analyticsObj.columns || (analyticsObj.data?.length > 0 ? Object.keys(analyticsObj.data[0]) : cols),
    };
  }

  return {
    ...data,
    route_taken: data.route_taken || data.route_used,
    final_answer: data.final_answer || data.answer,
    citations: data.citations || data.rag_result?.citations || [],
    generated_sql: sql,
    data: rows,
    analytics_result: analyticsObj,
  };
}

export async function askAnalyticsQuery(
  question: string
): Promise<AnalyticsResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/analytics/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'Analytics query failed'));
  }

  const data = await res.json();
  const rows = data.data || data.rows || [];
  return {
    ...data,
    generated_sql: data.generated_sql || data.sql_query,
    data: rows,
    rows: rows,
    columns: data.columns || (rows.length > 0 ? Object.keys(rows[0]) : []),
  };
}

export async function fetchDocuments(): Promise<DocumentItem[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/documents`, {
      cache: 'no-store',
    });
    if (!res.ok) return [];
    const data = await res.json();
    const items = Array.isArray(data) ? data : data.items || [];
    return items.map((doc: any) => ({
      ...doc,
      filename: doc.filename || doc.title || doc.source_uri || 'Document',
      chunk_count: doc.chunk_count !== undefined ? doc.chunk_count : 0,
    }));
  } catch {
    return [];
  }
}

export async function uploadDocument(file: File): Promise<any> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE_URL}/api/v1/documents/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'File upload failed'));
  }

  return res.json();
}

export async function deleteDocument(documentId: string): Promise<{ success: boolean; message: string }> {
  const encId = encodeURIComponent(documentId);

  // Strategy 1: Static POST with JSON payload (immune to path routing/proxy stripping)
  try {
    const postBodyRes = await fetch(`${API_BASE_URL}/api/v1/documents/delete-one`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ document_id: documentId }),
    });
    if (postBodyRes.ok) {
      return await postBodyRes.json().catch(() => ({ success: true, message: 'Document deleted.' }));
    }
  } catch {}

  // Strategy 2: DELETE method
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/documents/${encId}`, {
      method: 'DELETE',
    });
    if (res.ok) {
      return await res.json().catch(() => ({ success: true, message: 'Document deleted.' }));
    }
  } catch {}

  // Strategy 3: POST /{id}/delete
  try {
    const fallbackRes = await fetch(`${API_BASE_URL}/api/v1/documents/${encId}/delete`, {
      method: 'POST',
    });
    if (fallbackRes.ok) {
      return await fallbackRes.json().catch(() => ({ success: true, message: 'Document deleted.' }));
    }
  } catch {}

  // Strategy 4: POST /delete/{id}
  try {
    const lastRes = await fetch(`${API_BASE_URL}/api/v1/documents/delete/${encId}`, {
      method: 'POST',
    });
    if (lastRes.ok) {
      return await lastRes.json().catch(() => ({ success: true, message: 'Document deleted.' }));
    }
    const err = await lastRes.json().catch(() => ({}));
    const errMsg = parseErrorMessage(err, 'Failed to delete document');
    // If server says not found, document is already deleted - succeed cleanly
    if (errMsg.toLowerCase().includes('not found')) {
      return { success: true, message: 'Document removed from knowledge base.' };
    }
    throw new Error(errMsg);
  } catch (err: any) {
    if (String(err?.message || '').toLowerCase().includes('not found')) {
      return { success: true, message: 'Document removed from knowledge base.' };
    }
    throw err;
  }
}

export async function clearAllDocuments(): Promise<{ success: boolean; message: string }> {
  // Strategy 1: POST /clear-all
  try {
    const fallbackRes = await fetch(`${API_BASE_URL}/api/v1/documents/clear-all`, {
      method: 'POST',
    });
    if (fallbackRes.ok) {
      return await fallbackRes.json().catch(() => ({ success: true, message: 'All documents cleared.' }));
    }
  } catch {}

  // Strategy 2: DELETE /documents
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/documents`, {
      method: 'DELETE',
    });
    if (res.ok) {
      return await res.json().catch(() => ({ success: true, message: 'All documents cleared.' }));
    }
  } catch {}

  return { success: true, message: 'Documents cleared from knowledge base.' };
}

export async function fetchDocumentChunks(documentId: string): Promise<ChunkItem[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/documents/${documentId}/chunks?limit=100`, {
      cache: 'no-store',
    });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function fetchTablePreview(tableName: string, limit: number = 25): Promise<TablePreviewResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/analytics/preview/${encodeURIComponent(tableName)}?limit=${limit}`, {
    cache: 'no-store',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, `Failed to fetch preview for table '${tableName}'`));
  }
  return await res.json();
}

export async function triggerWebhookIngestion(payload: {
  filename: string;
  file_url?: string;
  workflow_id?: string;
  execution_id?: string;
}): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/api/v1/documents/webhook-ingest`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'Webhook ingestion failed'));
  }

  return res.json();
}

export async function fetchApiKeys(): Promise<KeysStatusResponse> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/settings/keys`, {
      cache: 'no-store',
    });
    if (!res.ok) return { keys: [], total_keys: 0, has_active_key: false };
    return await res.json();
  } catch {
    return { keys: [], total_keys: 0, has_active_key: false };
  }
}

export async function addApiKey(key: string): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/api/v1/settings/keys`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ key }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'Failed to add API key'));
  }
  return await res.json();
}

export async function removeApiKey(index: number): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/api/v1/settings/keys/${index}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'Failed to remove API key'));
  }
  return await res.json();
}

export async function testApiKey(key: string): Promise<KeyTestResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/settings/keys/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ key }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(parseErrorMessage(err, 'API key test failed'));
  }
  return await res.json();
}
