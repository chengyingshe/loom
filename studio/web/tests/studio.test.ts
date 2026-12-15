import { describe, expect, it, vi } from 'vitest';
import { PALETTE_TYPES, importBuilderSource, exportWorkflow, replayRun, journalRows, nodeStatuses } from '../src/studio';
import type { WorkflowSpec } from '../src/converter';
import realHumanJournal from './fixtures/real-human-journal.json';
import realRuleJournal from './fixtures/real-rule-journal.json';

describe('studio API helpers', () => {
  it('imports builder source through the backend', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ spec: { name: 'demo' }, report: { recognized: [] } }), { status: 200 }));
    const result = await importBuilderSource('Workflow("demo")', fetcher);
    expect(fetcher).toHaveBeenCalledWith('/api/import', expect.objectContaining({ method: 'POST' }));
    expect(result.spec.name).toBe('demo');
  });
  it('exports a workflow as a downloadable script payload', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ source: 'print(1)' }), { status: 200 }));
    await expect(exportWorkflow({ name: 'demo', nodes: [], edges: [] }, fetcher)).resolves.toBe('print(1)');
  });
  it('replays a run and normalizes journal rows', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ events: [{ seq: 0, kind: 'human_pending', activation_id: 'a', prompt: 'approve' }] }), { status: 200 }));
    const run = await replayRun('run-1', fetcher);
    expect(fetcher).toHaveBeenCalledWith('/api/runs/run-1/replay', expect.objectContaining({
      method: 'POST', body: JSON.stringify({}),
    }));
    expect(journalRows(run)).toEqual([{ nodeId: 'a', status: 'paused', message: 'approve', approval: true, kind: 'human_pending', seq: 0 }]);
    expect(nodeStatuses(journalRows(run))).toEqual({ a: 'paused' });
  });

  it('maps real completed and failed event kinds to node statuses', async () => {
    const completed = journalRows({ events: [
      { seq: 0, kind: 'node_completed', activation_id: 'start', outputs: {} },
    ] });
    const failed = journalRows({ events: [
      { seq: 0, kind: 'node_retry', node_id: 'check', attempt: 1 },
      { seq: 1, kind: 'node_completed', activation_id: 'check', outputs: { error: { code: 'gate_failed' }, terminal: true } },
    ] });
    expect(nodeStatuses(completed)).toEqual({ start: 'completed' });
    expect(nodeStatuses(failed)).toEqual({ check: 'failed' });
  });

  it('keeps the requested palette to exactly eight types', () => {
    expect(PALETTE_TYPES).toEqual(['rule', 'llm', 'agent', 'gate', 'human', 'branch', 'parallel', 'loop']);
  });

  it('preserves opaque rule metadata in a flow node', async () => {
    const { specToFlow } = await import('../src/converter');
    const spec: WorkflowSpec = { name: 'opaque', entry: 'opaque-1', nodes: [{ id: 'opaque-1', type: 'rule', label: 'opaque', config: { opaque: true } }], edges: [] };
    const flow = specToFlow(spec);
    expect(flow.nodes[0].data.config).toEqual({ opaque: true });
  });

  it('replays the real backend human_pending journal evidence', () => {
    const rows = journalRows(realHumanJournal.replay);
    expect(realHumanJournal.run.status).toBe('paused');
    expect(rows).toEqual([{ nodeId: 'ask', status: 'paused', message: 'Approve this report', approval: true, kind: 'human_pending', seq: 0 }]);
    expect(nodeStatuses(rows)).toEqual({ ask: 'paused' });
  });

  it('derives completed and failed states from real backend journal events', () => {
    const completed = journalRows(realRuleJournal.completed.replay);
    const failed = journalRows(realRuleJournal.failed.replay);
    expect(realRuleJournal.completed.run.status).toBe('completed');
    expect(realRuleJournal.failed.run.status).toBe('failed');
    expect(nodeStatuses(completed)).toEqual({ start: 'completed', finish: 'completed' });
    expect(nodeStatuses(failed)).toEqual({ check: 'failed' });
  });
});
