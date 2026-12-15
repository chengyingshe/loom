/**
 * Pure-function undo/redo history for canvas operations.
 * Each action is reversible; new actions clear the redo stack.
 */

import type { FlowNode, FlowEdge } from './converter';

export type CanvasSnapshot = {
  nodes: FlowNode[];
  edges: FlowEdge[];
};

export type CanvasAction =
  | { type: 'addNode'; node: FlowNode }
  | { type: 'removeNode'; node: FlowNode; connectedEdges: FlowEdge[] }
  | { type: 'addEdge'; edge: FlowEdge }
  | { type: 'removeEdge'; edge: FlowEdge }
  | { type: 'moveNode'; nodeId: string; from: { x: number; y: number }; to: { x: number; y: number } };

export type HistoryState = {
  undoStack: CanvasAction[];
  redoStack: CanvasAction[];
  canUndo: boolean;
  canRedo: boolean;
};

export function createHistoryState(): HistoryState {
  return { undoStack: [], redoStack: [], canUndo: false, canRedo: false };
}

export function pushAction(state: HistoryState, action: CanvasAction): HistoryState {
  return {
    undoStack: [...state.undoStack, action],
    redoStack: [], // New action clears redo
    canUndo: true,
    canRedo: false,
  };
}

function applyInverse(action: CanvasAction, canvas: CanvasSnapshot): CanvasSnapshot {
  switch (action.type) {
    case 'addNode':
      return {
        nodes: canvas.nodes.filter((n) => n.id !== action.node.id),
        edges: canvas.edges,
      };
    case 'removeNode':
      return {
        nodes: [...canvas.nodes, action.node],
        edges: [...canvas.edges, ...action.connectedEdges],
      };
    case 'addEdge':
      return {
        nodes: canvas.nodes,
        edges: canvas.edges.filter((e) => e.id !== action.edge.id),
      };
    case 'removeEdge':
      return {
        nodes: canvas.nodes,
        edges: [...canvas.edges, action.edge],
      };
    case 'moveNode':
      return {
        nodes: canvas.nodes.map((n) =>
          n.id === action.nodeId ? { ...n, position: { ...action.from } } : n,
        ),
        edges: canvas.edges,
      };
  }
}

function applyForward(action: CanvasAction, canvas: CanvasSnapshot): CanvasSnapshot {
  switch (action.type) {
    case 'addNode':
      return {
        nodes: [...canvas.nodes, action.node],
        edges: canvas.edges,
      };
    case 'removeNode':
      return {
        nodes: canvas.nodes.filter((n) => n.id !== action.node.id),
        edges: canvas.edges.filter(
          (e) => e.source !== action.node.id && e.target !== action.node.id,
        ),
      };
    case 'addEdge':
      return {
        nodes: canvas.nodes,
        edges: [...canvas.edges, action.edge],
      };
    case 'removeEdge':
      return {
        nodes: canvas.nodes,
        edges: canvas.edges.filter((e) => e.id !== action.edge.id),
      };
    case 'moveNode':
      return {
        nodes: canvas.nodes.map((n) =>
          n.id === action.nodeId ? { ...n, position: { ...action.to } } : n,
        ),
        edges: canvas.edges,
      };
  }
}

export function undo(
  state: HistoryState,
  canvas: CanvasSnapshot,
): { state: HistoryState; canvas: CanvasSnapshot } {
  if (state.undoStack.length === 0) return { state, canvas };
  const action = state.undoStack[state.undoStack.length - 1];
  const newUndo = state.undoStack.slice(0, -1);
  return {
    state: {
      undoStack: newUndo,
      redoStack: [...state.redoStack, action],
      canUndo: newUndo.length > 0,
      canRedo: true,
    },
    canvas: applyInverse(action, canvas),
  };
}

export function redo(
  state: HistoryState,
  canvas: CanvasSnapshot,
): { state: HistoryState; canvas: CanvasSnapshot } {
  if (state.redoStack.length === 0) return { state, canvas };
  const action = state.redoStack[state.redoStack.length - 1];
  const newRedo = state.redoStack.slice(0, -1);
  return {
    state: {
      undoStack: [...state.undoStack, action],
      redoStack: newRedo,
      canUndo: true,
      canRedo: newRedo.length > 0,
    },
    canvas: applyForward(action, canvas),
  };
}
