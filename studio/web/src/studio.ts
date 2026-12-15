import type { Layout, NodeRunStatus, WorkflowSpec } from './converter';

export type Fetcher = typeof fetch;
export const PALETTE_TYPES = ['rule', 'llm', 'agent', 'gate', 'human', 'branch', 'parallel', 'loop'] as const;
export type PaletteType = (typeof PALETTE_TYPES)[number];

export type JournalEvent = {
  seq?: number;
  kind?: string;
  activation_id?: string;
  node_id?: string;
  prompt?: string;
  outputs?: Record<string, unknown>;
  error?: { code?: string };
  attempt?: number;
  [key: string]: unknown;
};
export type JournalRow = {
  nodeId: string;
  status: string;
  message: string;
  approval: boolean;
  kind: string;
  seq?: number;
};
export type ImportResponse = {
  id: string;
  name: string;
  hash: string;
  spec: WorkflowSpec;
  layout?: Layout;
  report: { opaque?: string[]; warnings?: unknown[]; [key: string]: unknown };
};
export type ExportResponse = { hash: string; source: string; python: string; script_hash: string };
export type RunResponse = {
  id: string;
  status: string;
  events?: JournalEvent[];
  stop_reason?: string | null;
  hash?: string;
  approval_id?: string;
};
export type Approval = { id: string; run_id: string; prompt: string; status: string; response?: unknown };
export type ReplayRequest = { events?: JournalEvent[]; inputs?: Record<string, unknown> };

async function jsonRequest<T>(path: string, init: RequestInit, fetcher: Fetcher): Promise<T> {
  const response = await fetcher(path, init);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof payload?.detail === 'string' ? payload.detail : payload?.message;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return payload as T;
}

const jsonHeaders = { 'content-type': 'application/json' };

export function importBuilderSource(source: string, fetcher: Fetcher = fetch) {
  return jsonRequest<ImportResponse>('/api/import', {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({ source }),
  }, fetcher);
}

export async function exportWorkflow(spec: WorkflowSpec, fetcher: Fetcher = fetch): Promise<string> {
  const payload = await jsonRequest<ExportResponse>('/api/export', {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({ spec }),
  }, fetcher);
  return payload.source || payload.python || '';
}

export function startRun(specId: string, inputs: Record<string, unknown> = {}, fetcher: Fetcher = fetch) {
  return jsonRequest<RunResponse>(`/api/specs/${encodeURIComponent(specId)}/runs`, {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({ inputs }),
  }, fetcher);
}

export function replayRun(runId: string, fetcher: Fetcher = fetch, body: ReplayRequest = {}) {
  return jsonRequest<RunResponse>(`/api/runs/${encodeURIComponent(runId)}/replay`, {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify(body),
  }, fetcher);
}

export function stepRun(runId: string, fetcher: Fetcher = fetch) {
  return jsonRequest<RunResponse>(`/api/runs/${encodeURIComponent(runId)}/step`, {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({}),
  }, fetcher);
}

export function resumeRun(runId: string, fetcher: Fetcher = fetch) {
  return jsonRequest<RunResponse>(`/api/runs/${encodeURIComponent(runId)}/resume`, {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({}),
  }, fetcher);
}

export function startSteppedRun(specId: string, inputs: Record<string, unknown> = {}, breakpoints: string[] = [], fetcher: Fetcher = fetch) {
  return jsonRequest<RunResponse>(`/api/specs/${encodeURIComponent(specId)}/runs`, {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({ inputs, stepped: true, breakpoints }),
  }, fetcher);
}

export function listApprovals(fetcher: Fetcher = fetch) {
  return jsonRequest<Approval[]>('/api/approvals', { method: 'GET' }, fetcher);
}

export function decideApproval(approvalId: string, decision: 'approve' | 'reject', fetcher: Fetcher = fetch) {
  return jsonRequest<{ id: string; status: string }>(`/api/approvals/${encodeURIComponent(approvalId)}`, {
    method: 'POST', headers: jsonHeaders, body: JSON.stringify({ decision, response: {} }),
  }, fetcher);
}

function eventNodeId(event: JournalEvent): string {
  return String(event.activation_id ?? event.node_id ?? event.nodeId ?? event.node ?? '');
}

function eventStatus(event: JournalEvent): string {
  const kind = String(event.kind ?? event.status ?? event.event ?? 'info');
  const outputs = event.outputs ?? {};
  switch (kind) {
    case 'node_completed':
      if (outputs.error || outputs.terminal) return 'failed';
      if (outputs.blocked === true && outputs.passed === false && !outputs.used_fallback) return 'paused';
      return 'completed';
    case 'human_pending': return 'paused';
    case 'pending_writes': return 'running';
    case 'node_retry': return 'retry';
    case 'node_timeout': return 'failed';
    case 'node_cancelled': return 'cancelled';
    case 'node_skipped': return 'skipped';
    case 'breakpoint_hit': return 'paused';
    default: return kind;
  }
}

function eventMessage(event: JournalEvent, kind: string): string {
  const outputs = event.outputs ?? {};
  const error = (outputs.error ?? event.error) as { code?: string } | undefined;
  if (event.prompt) return String(event.prompt);
  if (event.message) return String(event.message);
  if (event.detail) return String(event.detail);
  if (error?.code) return String(error.code);
  if (kind === 'node_retry') return `Retry attempt ${event.attempt ?? ''}`.trim();
  if (kind === 'pending_writes') return 'Pending writes';
  if (outputs.blocked === true) return 'Gate blocked';
  return kind;
}

export function journalRows(run: { events?: JournalEvent[] }): JournalRow[] {
  return (run.events || []).map((event) => {
    const kind = String(event.kind ?? event.status ?? event.event ?? 'info');
    return {
      nodeId: eventNodeId(event),
      status: eventStatus(event),
      message: eventMessage(event, kind),
      approval: kind === 'human_pending' || event.status === 'paused' || event.approval === true || event.type === 'approval',
      kind,
      seq: event.seq,
    };
  });
}

const KNOWN_STATUSES = new Set<string>(['idle', 'running', 'completed', 'failed', 'paused', 'retry', 'skipped', 'cancelled']);

export function nodeStatuses(rows: JournalRow[]): Record<string, NodeRunStatus> {
  const statuses: Record<string, NodeRunStatus> = {};
  for (const row of rows) {
    if (!row.nodeId) continue;
    statuses[row.nodeId] = (KNOWN_STATUSES.has(row.status) ? row.status : 'running') as NodeRunStatus;
  }
  return statuses;
}

export function downloadText(filename: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/x-python' }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
