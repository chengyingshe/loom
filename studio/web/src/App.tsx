import { useCallback, useEffect, useMemo, useState } from 'react';
import { ReactFlow, Background, Controls, MiniMap, addEdge, useEdgesState, useNodesState, type Connection, type Edge } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { flowToSpec, specToFlow, type FlowNode, type WorkflowSpec, type Layout } from './converter';
import './style.css';

const API = '/api';
const emptySpec: WorkflowSpec = { spec_version: 1, name: 'untitled', entry: '', nodes: [], edges: [] };
const registryFallback = ['rule', 'skill', 'llm', 'agent', 'gate', 'human', 'branch', 'parallel', 'loop', 'subworkflow'];

function App() {
  const [spec, setSpec] = useState<WorkflowSpec>(emptySpec);
  const [layout, setLayout] = useState<Layout>({});
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selected, setSelected] = useState<FlowNode | null>(null);
  const [sid, setSid] = useState<string | null>(null);
  const [message, setMessage] = useState('Loading registry…');
  const [registry, setRegistry] = useState(registryFallback);

  useEffect(() => { fetch(`${API}/registry`).then(r => r.json()).then(d => { setRegistry(d.node_types || registryFallback); setMessage('Ready'); }).catch(() => setMessage('Backend unavailable — editing locally')); }, []);
  const refreshFlow = useCallback((nextSpec: WorkflowSpec, nextLayout: Layout = layout) => { const flow = specToFlow(nextSpec, nextLayout); setNodes(flow.nodes); setEdges(flow.edges); }, [layout, setEdges, setNodes]);
  const onConnect = useCallback((connection: Connection) => setEdges(current => addEdge({ ...connection, type: 'smoothstep' }, current)), [setEdges]);
  const updateSelected = (field: 'id' | 'type' | 'config', value: string) => {
    if (!selected) return;
    let parsed: unknown = value;
    if (field === 'config') try { parsed = JSON.parse(value); } catch { return; }
    const updated = { ...selected.data, [field]: parsed } as FlowNode['data'];
    setNodes(current => current.map(n => n.id === selected.id ? { ...n, id: field === 'id' ? String(value) : n.id, data: updated } : n));
    setSelected({ ...selected, data: updated });
  };
  const current = useMemo(() => flowToSpec({ nodes, edges }, spec), [nodes, edges, spec]);
  const save = async () => { const body = { spec: current.spec, layout: current.layout }; const response = await fetch(sid ? `${API}/specs/${sid}` : `${API}/specs`, { method: sid ? 'PUT' : 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }); const result = await response.json(); if (response.ok) { setSid(result.id || sid); setSpec(current.spec); setLayout(current.layout); setMessage(`Saved ${result.hash || ''}`); } else setMessage(result.detail || 'Save failed'); };
  const validate = async () => { const response = await fetch(`${API}/validate`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ spec: current.spec, layout: current.layout }) }); const result = await response.json(); setMessage(result.valid ? '✓ Valid workflow' : `✗ ${result.issues?.map((i: { message: string }) => i.message).join('; ') || 'Invalid'}`); };
  const addNode = (type: string) => { const id = `${type}-${nodes.length + 1}`; const node: FlowNode = { id, type: 'workflow', position: { x: 100 + nodes.length * 30, y: 100 + nodes.length * 30 }, data: { id, type, config: {} } }; setNodes(n => [...n, node]); setSelected(node); };
  return <main><header><h1>LOOM Studio</h1><span className="status">{message}</span><button onClick={validate}>Validate</button><button onClick={save}>Save</button></header><section className="workspace"><aside className="palette"><h2>Nodes</h2>{registry.map(type => <button key={type} onClick={() => addNode(type)}>＋ {type}</button>)}</aside><div className="canvas"><ReactFlow nodes={nodes} edges={edges} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange} onConnect={onConnect} onNodeClick={(_, node) => setSelected(node as FlowNode)} fitView><Background /><Controls /><MiniMap /></ReactFlow></div><aside className="panel"><h2>Properties</h2>{selected ? <><label>ID<input value={selected.data.id} onChange={e => updateSelected('id', e.target.value)} /></label><label>Type<select value={selected.data.type} onChange={e => updateSelected('type', e.target.value)}>{registry.map(t => <option key={t}>{t}</option>)}</select></label><label>Config (JSON)<textarea value={JSON.stringify(selected.data.config ?? {}, null, 2)} onChange={e => updateSelected('config', e.target.value)} /></label></> : <p>Select a node to edit it.</p>}<details><summary>Spec preview</summary><pre>{JSON.stringify(current.spec, null, 2)}</pre></details></aside></section></main>;
}
export default App;
