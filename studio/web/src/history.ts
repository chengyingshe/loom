/**
 * Pure-function undo/redo history for canvas operations.
 * Each action is reversible; new actions clear the redo stack.
 */

import type { FlowNode, FlowEdge } from './converter';

export type CanvasSnapshot = {
  nodes: FlowNode[];
  edges: FlowEdge[];
};

export type EdgeUpdate = { oldEdge: FlowEdge; newEdge: FlowEdge };

export type CanvasAction =
  | { type: 'addNode'; node: FlowNode }
  | { type: 'removeNode'; node: FlowNode; connectedEdges: FlowEdge[] }
  | { type: 'addEdge'; edge: FlowEdge }
  | { type: 'removeEdge'; edge: FlowEdge }
  | { type: 'moveNode'; nodeId: string; from: { x: number; y: number }; to: { x: number; y: number } }
  | { type: 'updateNode'; nodeId: string; before: FlowNode; after: FlowNode; edgeUpdates?: EdgeUpdate[] };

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
    case 'updateNode': {
      // Restore the before node (by matching on the *after* id which is current in canvas)
      const afterId = action.after.id;
      let restoredEdges = canvas.edges;
      if (action.edgeUpdates?.length) {
        for (const eu of action.edgeUpdates) {
          restoredEdges = restoredEdges.map((e) => e.id === eu.newEdge.id ? { ...eu.oldEdge } : e);
        }
      }
      return {
        nodes: canvas.nodes.map((n) => n.id === afterId ? { ...action.before } : n),
        edges: restoredEdges,
      };
    }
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
    case 'updateNode': {
      const beforeId = action.before.id;
      let updatedEdges = canvas.edges;
      if (action.edgeUpdates?.length) {
        for (const eu of action.edgeUpdates) {
          updatedEdges = updatedEdges.map((e) => e.id === eu.oldEdge.id ? { ...eu.newEdge } : e);
        }
      }
      return {
        nodes: canvas.nodes.map((n) => n.id === beforeId ? { ...action.after } : n),
        edges: updatedEdges,
      };
    }
  }
}

/**
 * Compare previous and next node arrays to extract meaningful canvas actions.
 * Only records position changes (moveNode) and removals (removeNode).
 * Ignores selection, dimensions, and other React Flow internal changes.
 */
export function extractNodeChanges(
  prevNodes: FlowNode[],
  nextNodes: FlowNode[],
  prevEdges?: FlowEdge[],
  nextEdges?: FlowEdge[],
): CanvasAction[] {
  const actions: CanvasAction[] = [];
  const nextMap = new Map(nextNodes.map((n) => [n.id, n]));
  const prevMap = new Map(prevNodes.map((n) => [n.id, n]));

  // Detect removals
  for (const prev of prevNodes) {
    if (!nextMap.has(prev.id)) {
      // Find edges connected to this node that were also removed
      const connectedEdges = (prevEdges ?? []).filter(
        (e) => (e.source === prev.id || e.target === prev.id) &&
               !(nextEdges ?? []).some((ne) => ne.id === e.id),
      );
      actions.push({ type: 'removeNode', node: prev, connectedEdges });
    }
  }

  // Detect position changes
  for (const next of nextNodes) {
    const prev = prevMap.get(next.id);
    if (prev && (prev.position.x !== next.position.x || prev.position.y !== next.position.y)) {
      actions.push({
        type: 'moveNode',
        nodeId: next.id,
        from: { ...prev.position },
        to: { ...next.position },
      });
    }
  }

  return actions;
}

/**
 * Compare previous and next edge arrays to detect removed edges.
 * @param pendingRemoveNodeIds — node IDs that are being deleted in the same user operation.
 *   Edges connected to these nodes are skipped here; they will be captured as
 *   connectedEdges in the removeNode action instead, ensuring a single undo step.
 */
export function extractEdgeChanges(
  prevEdges: FlowEdge[],
  nextEdges: FlowEdge[],
  pendingRemoveNodeIds?: Set<string>,
): CanvasAction[] {
  const actions: CanvasAction[] = [];
  const nextIds = new Set(nextEdges.map((e) => e.id));
  for (const prev of prevEdges) {
    if (!nextIds.has(prev.id)) {
      // Skip edges whose endpoints are being removed as nodes
      if (pendingRemoveNodeIds?.size) {
        if (pendingRemoveNodeIds.has(prev.source) || pendingRemoveNodeIds.has(prev.target)) {
          continue;
        }
      }
      actions.push({ type: 'removeEdge', edge: prev });
    }
  }
  return actions;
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
