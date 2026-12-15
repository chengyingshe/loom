import { describe, expect, it, vi } from 'vitest';
import { importBuilderSource, exportWorkflow, replayRun, journalRows } from '../src/studio';

describe('studio API helpers', () => {
  it('imports builder source through the backend', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ spec: { name: 'demo' }, report: { recognized: [] } }), { status: 200 }));
    const result = await importBuilderSource('Workflow("demo")', fetcher);
    expect(fetcher).toHaveBeenCalledWith('/api/import', expect.objectContaining({ method: 'POST' }));
    expect(result.spec.name).toBe('demo');
  });
  it('exports a workflow as a downloadable script payload', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ source: 'print(1)' }), { status: 200 }));
    await expect(exportWorkflow({ name: 'demo' }, fetcher)).resolves.toBe('print(1)');
  });
  it('replays a run and normalizes journal rows', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ events: [{ node_id: 'a', status: 'paused', message: 'approve' }] }), { status: 200 }));
    const run = await replayRun('run-1', fetcher);
    expect(journalRows(run)).toEqual([{ nodeId: 'a', status: 'paused', message: 'approve', approval: true }]);
  });
});
