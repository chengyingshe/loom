import { describe, expect, it } from 'vitest';
import { flowToSpec, specToFlow } from '../src/converter';
const spec = { name: 'demo', entry: 'a', nodes: [{ id: 'a', type: 'rule', config: { fn: 'x' } }, { id: 'b', type: 'llm', config: {} }], edges: [{ source: 'a', target: 'b', kind: 'flow' }] };
describe('spec/flow conversion', () => {
  it('round trips nodes, edges and layout', () => {
    const flow = specToFlow(spec, { a: { x: 11, y: 22 }, b: { x: 30, y: 40 } });
    const result = flowToSpec(flow, spec);
    expect(result.spec).toEqual(spec);
    expect(result.layout).toEqual({ a: { x: 11, y: 22 }, b: { x: 30, y: 40 } });
  });
  it('keeps unknown node types and fields', () => expect(specToFlow(spec).nodes[0].data.config).toEqual({ fn: 'x' }));
});
