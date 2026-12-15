export type Fetcher = typeof fetch;
export type JournalRow = { nodeId: string; status: string; message: string; approval: boolean };

async function jsonRequest(path: string, init: RequestInit, fetcher: Fetcher) {
  const response = await fetcher(path, init);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.detail || payload.message || `Request failed (${response.status})`);
  return payload;
}

export function importBuilderSource(source: string, fetcher: Fetcher = fetch) {
  return jsonRequest('/api/import', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source }) }, fetcher) as Promise<{ spec: any; layout?: Record<string, { x: number; y: number }>; report: any }>;
}

export async function exportWorkflow(spec: any, fetcher: Fetcher = fetch): Promise<string> {
  const payload = await jsonRequest('/api/export', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ spec }) }, fetcher);
  return payload.source || payload.script || '';
}

export function replayRun(runId: string, fetcher: Fetcher = fetch) {
  return jsonRequest(`/api/runs/${encodeURIComponent(runId)}/replay`, { method: 'POST' }, fetcher) as Promise<{ events?: any[] }>;
}

export function journalRows(run: { events?: any[] }): JournalRow[] {
  return (run.events || []).map((event: any) => ({
    nodeId: String(event.node_id || event.nodeId || event.node || ''),
    status: String(event.status || event.event || 'info'),
    message: String(event.message || event.detail || ''),
    approval: event.status === 'paused' || event.approval === true || event.type === 'approval',
  }));
}
