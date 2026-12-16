import { describe, expect, it } from 'vitest';
import {
  createHistoryState, pushAction, undo, redo,
  extractNodeChanges, extractEdgeChanges,
  type HistoryState, type CanvasAction,
} from '../src/history';
import type { FlowNode, FlowEdge } from '../src/converter';

function makeNode(id: string): FlowNode {
  return { id, type: 'workflow', position: { x: 0, y: 0 }, data: { id, type: 'rule', config: {} } };
}

function makeEdge(id: string, source: string, target: string): FlowEdge {
  return { id, source, target };
}

describe('history undo/redo', () => {
  it('starts with empty undo and redo stacks', () => {
    const state = createHistoryState();
    expect(state.undoStack).toHaveLength(0);
    expect(state.redoStack).toHaveLength(0);
    expect(state.canUndo).toBe(false);
    expect(state.canRedo).toBe(false);
  });

  it('pushing an action makes canUndo true and clears redo', () => {
    let state = createHistoryState();
    const action: CanvasAction = {
      type: 'addNode',
      node: makeNode('a'),
    };
    state = pushAction(state, action);
    expect(state.canUndo).toBe(true);
    expect(state.canRedo).toBe(false);
    expect(state.undoStack).toHaveLength(1);
  });

  it('undo reverses an addNode action', () => {
    let state = createHistoryState();
    const node = makeNode('a');
    state = pushAction(state, { type: 'addNode', node });
    const result = undo(state, { nodes: [node], edges: [] });
    expect(result.canvas.nodes).toHaveLength(0);
    expect(result.state.canUndo).toBe(false);
    expect(result.state.canRedo).toBe(true);
  });

  it('redo restores an undone addNode', () => {
    let state = createHistoryState();
    const node = makeNode('a');
    state = pushAction(state, { type: 'addNode', node });
    const afterUndo = undo(state, { nodes: [node], edges: [] });
    const afterRedo = redo(afterUndo.state, afterUndo.canvas);
    expect(afterRedo.canvas.nodes).toHaveLength(1);
    expect(afterRedo.canvas.nodes[0].id).toBe('a');
    expect(afterRedo.state.canUndo).toBe(true);
    expect(afterRedo.state.canRedo).toBe(false);
  });

  it('undo reverses a removeNode action', () => {
    let state = createHistoryState();
    const node = makeNode('a');
    state = pushAction(state, { type: 'removeNode', node, connectedEdges: [] });
    const result = undo(state, { nodes: [], edges: [] });
    expect(result.canvas.nodes).toHaveLength(1);
    expect(result.canvas.nodes[0].id).toBe('a');
  });

  it('undo reverses an addEdge action', () => {
    let state = createHistoryState();
    const edge = makeEdge('e1', 'a', 'b');
    state = pushAction(state, { type: 'addEdge', edge });
    const result = undo(state, { nodes: [], edges: [edge] });
    expect(result.canvas.edges).toHaveLength(0);
  });

  it('undo reverses a removeEdge action', () => {
    let state = createHistoryState();
    const edge = makeEdge('e1', 'a', 'b');
    state = pushAction(state, { type: 'removeEdge', edge });
    const result = undo(state, { nodes: [], edges: [] });
    expect(result.canvas.edges).toHaveLength(1);
    expect(result.canvas.edges[0].id).toBe('e1');
  });

  it('new action after undo clears redo stack', () => {
    let state = createHistoryState();
    const nodeA = makeNode('a');
    const nodeB = makeNode('b');
    state = pushAction(state, { type: 'addNode', node: nodeA });
    const afterUndo = undo(state, { nodes: [nodeA], edges: [] });
    expect(afterUndo.state.canRedo).toBe(true);
    // New action should clear redo
    const afterNew = pushAction(afterUndo.state, { type: 'addNode', node: nodeB });
    expect(afterNew.canRedo).toBe(false);
    expect(afterNew.redoStack).toHaveLength(0);
  });

  it('undo/redo on empty stacks is a no-op', () => {
    const state = createHistoryState();
    const canvas = { nodes: [makeNode('a')], edges: [] };
    const undoResult = undo(state, canvas);
    expect(undoResult.canvas).toBe(canvas);
    expect(undoResult.state).toBe(state);
    const redoResult = redo(state, canvas);
    expect(redoResult.canvas).toBe(canvas);
    expect(redoResult.state).toBe(state);
  });

  it('handles moveNode undo/redo', () => {
    let state = createHistoryState();
    const before = { ...makeNode('a'), position: { x: 0, y: 0 } };
    const after = { ...makeNode('a'), position: { x: 100, y: 200 } };
    state = pushAction(state, { type: 'moveNode', nodeId: 'a', from: before.position, to: after.position });
    const result = undo(state, { nodes: [after], edges: [] });
    expect(result.canvas.nodes[0].position).toEqual({ x: 0, y: 0 });
    const restored = redo(result.state, result.canvas);
    expect(restored.canvas.nodes[0].position).toEqual({ x: 100, y: 200 });
  });

  it('handles multiple sequential actions correctly', () => {
    let state = createHistoryState();
    const nodeA = makeNode('a');
    const nodeB = makeNode('b');
    const edge = makeEdge('e1', 'a', 'b');
    state = pushAction(state, { type: 'addNode', node: nodeA });
    state = pushAction(state, { type: 'addNode', node: nodeB });
    state = pushAction(state, { type: 'addEdge', edge });
    expect(state.undoStack).toHaveLength(3);

    let canvas = { nodes: [nodeA, nodeB], edges: [edge] };
    // Undo addEdge
    const r1 = undo(state, canvas);
    expect(r1.canvas.edges).toHaveLength(0);
    // Undo addNode b
    const r2 = undo(r1.state, r1.canvas);
    expect(r2.canvas.nodes).toHaveLength(1);
    expect(r2.canvas.nodes[0].id).toBe('a');
  });

  it('undo reverses an updateNode (config change)', () => {
    let state = createHistoryState();
    const before = makeNode('a');
    const after = { ...makeNode('a'), data: { ...makeNode('a').data, config: { fn: 'new' } } };
    state = pushAction(state, { type: 'updateNode', nodeId: 'a', before, after });
    const result = undo(state, { nodes: [after], edges: [] });
    expect(result.canvas.nodes[0].data.config).toEqual({});
    const restored = redo(result.state, result.canvas);
    expect(restored.canvas.nodes[0].data.config).toEqual({ fn: 'new' });
  });

  it('undo reverses an updateNode (type change)', () => {
    let state = createHistoryState();
    const before = makeNode('a');
    const after = { ...makeNode('a'), data: { ...makeNode('a').data, type: 'llm' } };
    state = pushAction(state, { type: 'updateNode', nodeId: 'a', before, after });
    const result = undo(state, { nodes: [after], edges: [] });
    expect(result.canvas.nodes[0].data.type).toBe('rule');
  });

  it('undo reverses an updateNode (id change) including edge rewiring', () => {
    let state = createHistoryState();
    const before = makeNode('a');
    const after = { ...makeNode('a'), id: 'renamed', data: { ...makeNode('a').data, id: 'renamed' } };
    const edge = makeEdge('e1', 'a', 'b');
    const edgeAfter = makeEdge('e1', 'renamed', 'b');
    state = pushAction(state, { type: 'updateNode', nodeId: 'a', before, after, edgeUpdates: [{ oldEdge: edge, newEdge: edgeAfter }] });
    const result = undo(state, { nodes: [after], edges: [edgeAfter] });
    expect(result.canvas.nodes[0].id).toBe('a');
    expect(result.canvas.edges[0].source).toBe('a');
  });
});

describe('extractNodeChanges', () => {
  it('detects position changes and returns moveNode actions', () => {
    const prev: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 0, y: 0 }, data: { id: 'a', type: 'rule', config: {} } },
    ];
    const next: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 50, y: 60 }, data: { id: 'a', type: 'rule', config: {} } },
    ];
    const actions = extractNodeChanges(prev, next);
    expect(actions).toHaveLength(1);
    expect(actions[0]).toEqual({ type: 'moveNode', nodeId: 'a', from: { x: 0, y: 0 }, to: { x: 50, y: 60 } });
  });

  it('detects removed nodes and returns removeNode actions', () => {
    const prev: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 0, y: 0 }, data: { id: 'a', type: 'rule', config: {} } },
      { id: 'b', type: 'workflow', position: { x: 10, y: 10 }, data: { id: 'b', type: 'llm', config: {} } },
    ];
    const next: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 0, y: 0 }, data: { id: 'a', type: 'rule', config: {} } },
    ];
    const prevEdges: FlowEdge[] = [{ id: 'e1', source: 'a', target: 'b' }];
    const nextEdges: FlowEdge[] = [];
    const actions = extractNodeChanges(prev, next, prevEdges, nextEdges);
    expect(actions).toHaveLength(1);
    expect(actions[0].type).toBe('removeNode');
    if (actions[0].type === 'removeNode') {
      expect(actions[0].node.id).toBe('b');
      expect(actions[0].connectedEdges).toHaveLength(1);
    }
  });

  it('ignores selection/dimension-only changes', () => {
    const prev: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 0, y: 0 }, data: { id: 'a', type: 'rule', config: {} }, selected: false },
    ];
    const next: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 0, y: 0 }, data: { id: 'a', type: 'rule', config: {} }, selected: true },
    ];
    const actions = extractNodeChanges(prev, next);
    expect(actions).toHaveLength(0);
  });

  it('returns empty for identical arrays', () => {
    const nodes: FlowNode[] = [
      { id: 'a', type: 'workflow', position: { x: 0, y: 0 }, data: { id: 'a', type: 'rule', config: {} } },
    ];
    expect(extractNodeChanges(nodes, nodes)).toHaveLength(0);
  });
});

describe('extractEdgeChanges', () => {
  it('detects removed edges', () => {
    const prev: FlowEdge[] = [{ id: 'e1', source: 'a', target: 'b' }, { id: 'e2', source: 'b', target: 'c' }];
    const next: FlowEdge[] = [{ id: 'e1', source: 'a', target: 'b' }];
    const actions = extractEdgeChanges(prev, next);
    expect(actions).toHaveLength(1);
    expect(actions[0]).toEqual({ type: 'removeEdge', edge: { id: 'e2', source: 'b', target: 'c' } });
  });

  it('returns empty for identical edges', () => {
    const edges: FlowEdge[] = [{ id: 'e1', source: 'a', target: 'b' }];
    expect(extractEdgeChanges(edges, edges)).toHaveLength(0);
  });

  it('skips edges whose endpoints are in pendingRemoveNodeIds', () => {
    const prev: FlowEdge[] = [
      { id: 'e1', source: 'a', target: 'b' },
      { id: 'e2', source: 'b', target: 'c' },
    ];
    const next: FlowEdge[] = [];
    // Both edges removed because node 'b' is being deleted
    const actions = extractEdgeChanges(prev, next, new Set(['b']));
    expect(actions).toHaveLength(0); // All edges belong to the pending node removal
  });

  it('still reports standalone edge removals when no nodes pending', () => {
    const prev: FlowEdge[] = [
      { id: 'e1', source: 'a', target: 'b' },
      { id: 'e2', source: 'b', target: 'c' },
    ];
    const next: FlowEdge[] = [{ id: 'e1', source: 'a', target: 'b' }];
    const actions = extractEdgeChanges(prev, next, new Set());
    expect(actions).toHaveLength(1);
    expect(actions[0].type).toBe('removeEdge');
  });
});

describe('delete node with edges — single undo', () => {
  it('simulates xyflow change order: edges removed first, then node; results in one undo', () => {
    // This test simulates what happens in App.tsx when React Flow fires
    // onEdgesChange(remove) then onNodesChange(remove) for deleting node 'b'
    // which has edges e1(a→b) and e2(b→c).
    //
    // The fix: handleEdgesChange sees pending node removals and skips recording
    // those edges. handleNodesChange captures connectedEdges from current edges.
    let state = createHistoryState();
    const nodeA = { ...makeNode('a'), position: { x: 0, y: 0 } };
    const nodeB = { ...makeNode('b'), position: { x: 100, y: 0 } };
    const nodeC = { ...makeNode('c'), position: { x: 200, y: 0 } };
    const edge1 = makeEdge('e1', 'a', 'b');
    const edge2 = makeEdge('e2', 'b', 'c');

    // Step 1: handleEdgesChange fires first (xyflow removes edges before node)
    // With the fix, it should detect that 'b' is about to be removed and skip recording
    const prevEdges = [edge1, edge2];
    const nextEdges: FlowEdge[] = []; // both edges gone
    const pendingNodeIds = new Set(['b']); // we know 'b' is being deleted
    const edgeActions = extractEdgeChanges(prevEdges, nextEdges, pendingNodeIds);
    // Should produce NO standalone removeEdge actions
    expect(edgeActions).toHaveLength(0);

    // Step 2: handleNodesChange fires, captures connected edges from prevEdges
    const prevNodes = [nodeA, nodeB, nodeC];
    const nextNodes = [nodeA, nodeC];
    const nodeActions = extractNodeChanges(prevNodes, nextNodes, prevEdges, nextEdges);
    expect(nodeActions).toHaveLength(1);
    expect(nodeActions[0].type).toBe('removeNode');
    if (nodeActions[0].type === 'removeNode') {
      expect(nodeActions[0].node.id).toBe('b');
      expect(nodeActions[0].connectedEdges).toHaveLength(2);
    }

    // Record only the merged action
    for (const action of nodeActions) {
      state = pushAction(state, action);
    }
    expect(state.undoStack).toHaveLength(1); // ONE action, not two

    // Single undo restores everything
    const canvas = { nodes: nextNodes, edges: nextEdges };
    const result = undo(state, canvas);
    expect(result.canvas.nodes).toHaveLength(3);
    expect(result.canvas.edges).toHaveLength(2);
    expect(result.canvas.nodes.map((n) => n.id).sort()).toEqual(['a', 'b', 'c']);
    expect(result.canvas.edges.map((e) => e.id).sort()).toEqual(['e1', 'e2']);
  });
});
