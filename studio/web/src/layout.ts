/**
 * Pure-function deterministic topological layout for workflow graphs.
 * Handles cycles gracefully via BFS layering with visited-set fallback.
 */

export type LayoutInput = {
  nodes: { id: string; type: string }[];
  edges: { source: string; target: string }[];
  existingLayout?: Record<string, { x: number; y: number }>;
};

export type LayoutResult = Record<string, { x: number; y: number }>;

const NODE_WIDTH = 220;
const NODE_HEIGHT = 140;
const PADDING_X = 80;
const PADDING_Y = 80;

/**
 * Compute a deterministic layered layout using topological sort (Kahn's algorithm).
 * Cycles are handled by breaking them when no zero-in-degree nodes remain.
 * Existing layout positions are preserved when provided.
 */
export function computeLayout(input: LayoutInput): LayoutResult {
  const { nodes, edges, existingLayout } = input;
  const result: LayoutResult = {};

  if (nodes.length === 0) return result;

  // Build adjacency and in-degree maps
  const nodeIds = new Set(nodes.map((n) => n.id));
  const adjOut = new Map<string, string[]>();
  const inDegree = new Map<string, number>();

  for (const id of nodeIds) {
    adjOut.set(id, []);
    inDegree.set(id, 0);
  }

  for (const edge of edges) {
    if (!nodeIds.has(edge.source) || !nodeIds.has(edge.target)) continue;
    adjOut.get(edge.source)!.push(edge.target);
    inDegree.set(edge.target, (inDegree.get(edge.target) ?? 0) + 1);
  }

  // Kahn's algorithm with cycle-breaking
  const layers: string[][] = [];
  const assigned = new Set<string>();
  let remaining = new Set(nodeIds);

  while (remaining.size > 0) {
    // Find all nodes with zero in-degree among remaining
    let layer: string[] = [];
    for (const id of remaining) {
      if ((inDegree.get(id) ?? 0) <= 0) {
        layer.push(id);
      }
    }

    // Cycle-breaking: if no zero-in-degree nodes, pick the lexicographically first remaining
    if (layer.length === 0) {
      const sorted = Array.from(remaining).sort();
      layer = [sorted[0]];
    }

    // Sort layer deterministically
    layer.sort();

    layers.push(layer);

    for (const id of layer) {
      assigned.add(id);
      remaining.delete(id);
      // Decrease in-degree of successors
      for (const target of adjOut.get(id) ?? []) {
        if (!assigned.has(target)) {
          inDegree.set(target, (inDegree.get(target) ?? 1) - 1);
        }
      }
    }
  }

  // Assign positions layer by layer
  for (let layerIdx = 0; layerIdx < layers.length; layerIdx++) {
    const layer = layers[layerIdx];
    for (let posIdx = 0; posIdx < layer.length; posIdx++) {
      const id = layer[posIdx];
      if (existingLayout?.[id]) {
        result[id] = { ...existingLayout[id] };
      } else {
        result[id] = {
          x: PADDING_X + posIdx * NODE_WIDTH,
          y: PADDING_Y + layerIdx * NODE_HEIGHT,
        };
      }
    }
  }

  return result;
}
