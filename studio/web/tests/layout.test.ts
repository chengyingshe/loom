import { describe, expect, it } from 'vitest';
import { computeLayout, type LayoutInput } from '../src/layout';

describe('computeLayout', () => {
  it('produces deterministic positions for the same input', () => {
    const input: LayoutInput = {
      nodes: [
        { id: 'a', type: 'rule' },
        { id: 'b', type: 'llm' },
        { id: 'c', type: 'gate' },
      ],
      edges: [
        { source: 'a', target: 'b' },
        { source: 'b', target: 'c' },
      ],
    };
    const first = computeLayout(input);
    const second = computeLayout(input);
    expect(first).toEqual(second);
  });

  it('assigns distinct positions to every node', () => {
    const input: LayoutInput = {
      nodes: [
        { id: 'a', type: 'rule' },
        { id: 'b', type: 'llm' },
        { id: 'c', type: 'gate' },
        { id: 'd', type: 'agent' },
      ],
      edges: [
        { source: 'a', target: 'b' },
        { source: 'a', target: 'c' },
        { source: 'b', target: 'd' },
        { source: 'c', target: 'd' },
      ],
    };
    const layout = computeLayout(input);
    const positions = Object.values(layout).map((p) => `${p.x},${p.y}`);
    expect(new Set(positions).size).toBe(4);
  });

  it('does not crash on a cycle and still places all nodes', () => {
    const input: LayoutInput = {
      nodes: [
        { id: 'a', type: 'rule' },
        { id: 'b', type: 'llm' },
        { id: 'c', type: 'gate' },
      ],
      edges: [
        { source: 'a', target: 'b' },
        { source: 'b', target: 'c' },
        { source: 'c', target: 'a' }, // cycle
      ],
    };
    const layout = computeLayout(input);
    expect(Object.keys(layout)).toEqual(expect.arrayContaining(['a', 'b', 'c']));
    expect(Object.keys(layout).length).toBe(3);
    // All positions should be finite numbers
    for (const pos of Object.values(layout)) {
      expect(Number.isFinite(pos.x)).toBe(true);
      expect(Number.isFinite(pos.y)).toBe(true);
    }
  });

  it('handles disconnected nodes', () => {
    const input: LayoutInput = {
      nodes: [
        { id: 'a', type: 'rule' },
        { id: 'orphan', type: 'llm' },
      ],
      edges: [],
    };
    const layout = computeLayout(input);
    expect(layout.a).toBeDefined();
    expect(layout.orphan).toBeDefined();
  });

  it('respects existing layout positions when provided', () => {
    const input: LayoutInput = {
      nodes: [
        { id: 'a', type: 'rule' },
        { id: 'b', type: 'llm' },
      ],
      edges: [{ source: 'a', target: 'b' }],
      existingLayout: { a: { x: 100, y: 200 } },
    };
    const layout = computeLayout(input);
    expect(layout.a).toEqual({ x: 100, y: 200 });
    expect(layout.b).toBeDefined();
  });

  it('is stable across repeated calls with cycles', () => {
    const input: LayoutInput = {
      nodes: [
        { id: 'x', type: 'loop' },
        { id: 'y', type: 'branch' },
        { id: 'z', type: 'parallel' },
      ],
      edges: [
        { source: 'x', target: 'y' },
        { source: 'y', target: 'z' },
        { source: 'z', target: 'x' },
        { source: 'y', target: 'x' },
      ],
    };
    const results = Array.from({ length: 5 }, () => computeLayout(input));
    for (let i = 1; i < results.length; i++) {
      expect(results[i]).toEqual(results[0]);
    }
  });
});
