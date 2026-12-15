import { Handle, Position, type NodeProps } from '@xyflow/react';
import type { FlowNodeData } from './converter';

export type WorkflowNodeProps = NodeProps & { onSelect?: (id: string) => void };

export function WorkflowNode({ data: rawData, selected, onSelect }: WorkflowNodeProps) {
  const data = rawData as FlowNodeData;
  const status = data.runStatus ?? 'idle';
  const config = data.config as Record<string, unknown> | undefined;
  const opaque = config?.opaque === true || data.label === 'opaque';
  return (
    <div className={`workflow-node status-${status}${selected ? ' selected' : ''}`}>
      <Handle type="target" position={Position.Left} />
      <button
        type="button"
        className="node-select nodrag"
        onClick={() => onSelect?.(data.id)}
        aria-label={`Select node ${data.id} (${data.type})`}
      >
        <span className="node-id">{data.id}</span>
        <span className="node-type">{data.type}</span>
      </button>
      {data.label ? <span className="node-label">{String(data.label)}</span> : null}
      {opaque ? <span className="opaque-badge">opaque</span> : null}
      <span className={`node-status status-${status}`}>{status}</span>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
