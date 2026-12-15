export type SpecNode = { id: string; type: string; [key: string]: unknown };
export type WorkflowSpec = { nodes: SpecNode[]; edges?: Record<string, unknown>[]; [key: string]: unknown };
export type NodeRunStatus = 'idle' | 'running' | 'completed' | 'failed' | 'paused' | 'retry' | 'skipped' | 'cancelled';
export type FlowNodeData = SpecNode & { runStatus?: NodeRunStatus };
export type FlowNode = { id: string; type: string; position: { x: number; y: number }; data: FlowNodeData; selected?: boolean; className?: string };
export type FlowEdge = { id: string; source: string; target: string; [key: string]: unknown };
export type Layout = Record<string, { x: number; y: number }>;

export function specToFlow(spec: WorkflowSpec, layout: Layout = {}): { nodes: FlowNode[]; edges: FlowEdge[] } {
  const nodes = (spec.nodes || []).map((node, index) => ({
    id: node.id, type: 'workflow', position: layout[node.id] || { x: (index % 4) * 240, y: Math.floor(index / 4) * 140 }, data: structuredClone(node),
  }));
  const edges = (spec.edges || []).map((edge, index) => ({ ...edge, id: String(edge.id || `${edge.source}-${edge.target}-${index}`) } as FlowEdge));
  return { nodes, edges };
}

export function flowToSpec(flow: { nodes: FlowNode[]; edges: FlowEdge[] }, original: WorkflowSpec): { spec: WorkflowSpec; layout: Layout } {
  const layout: Layout = {};
  const nodes = flow.nodes.map((node) => {
    layout[node.id] = { ...node.position };
    const { runStatus: _runStatus, ...specNode } = node.data;
    return structuredClone(specNode);
  });
  const edges = flow.edges.map(({ id: _id, ...edge }) => structuredClone(edge));
  return { spec: { ...structuredClone(original), nodes, edges }, layout };
}
