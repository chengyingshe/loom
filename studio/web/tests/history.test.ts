import { describe, expect, it } from 'vitest';
import {
  createHistoryState, pushAction, undo, redo,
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
});
