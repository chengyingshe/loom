import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ReactFlow, Background, Controls, MiniMap, addEdge, useEdgesState, useNodesState, useReactFlow, ReactFlowProvider,
  applyNodeChanges, applyEdgeChanges,
  type Connection, type NodeProps, type NodeTypes, type NodeChange, type EdgeChange,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  flowToSpec, specToFlow, type FlowEdge, type FlowNode, type FlowNodeData, type Layout, type WorkflowSpec,
} from './converter';
import {
  PALETTE_TYPES, decideApproval, downloadText, exportWorkflow, importBuilderSource,
  journalRows, listApprovals, nodeStatuses, replayRun, startRun,
  stepRun, resumeRun, startSteppedRun,
  type Approval, type JournalEvent, type JournalRow,
} from './studio';
import {
  createDebugState, stepForward, stepBackward, toggleBreakpoint,
  cursorEvents,
  createSteppedRunState, resetSteppedState, updateSteppedState,
  toggleSteppedBreakpoint, breakpointNodeId, activeDebugIO,
  setCursor, shouldShowCursorControls, cursorToLatest, applyCursorView,
  type DebugState, type SteppedRunState,
} from './debug';
import { WorkflowNode } from './WorkflowNode';
import { NODE_FIELDS, applyFieldInput, configToForm, formToConfig, parseConfigEdit, syncFormForTypeChange, type FormValues } from './nodeConfig';
import { computeLayout, type LayoutInput } from './layout';
import { createHistoryState, pushAction, undo, redo, extractNodeChanges, type HistoryState, type CanvasAction } from './history';
import { isCanvasDirty, listTemplates, loadTemplate } from './templates';
import './style.css';

const API = '/api';
const jsonHeaders = { 'content-type': 'application/json' };
const emptySpec: WorkflowSpec = { spec_version: 1, name: 'untitled', entry: '', nodes: [], edges: [] };

/** MiniMap node color based on run status */
function miniMapNodeColor(node: FlowNode): string {
  const status = (node.data as FlowNodeData).runStatus ?? 'idle';
  switch (status) {
    case 'completed': return '#16a34a';
    case 'failed': return '#dc2626';
    case 'running':
    case 'retry': return '#2563eb';
    case 'paused': return '#d97706';
    case 'skipped':
    case 'cancelled': return '#94a3b8';
    default: return '#cbd5e1';
  }
}

function AppInner() {
  const { fitView } = useReactFlow();
  const [spec, setSpec] = useState<WorkflowSpec>(emptySpec);
  const [layout, setLayout] = useState<Layout>({});
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<FlowEdge>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [sid, setSid] = useState<string | null>(null);
  const [message, setMessage] = useState('Loading registry…');
  const [registry, setRegistry] = useState<string[]>([...PALETTE_TYPES]);
  const [source, setSource] = useState('');
  const [journal, setJournal] = useState<JournalRow[]>([]);
  const [runId, setRunId] = useState('');
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [configText, setConfigText] = useState('{}');
  const [configError, setConfigError] = useState('');
  const [formValues, setFormValues] = useState<FormValues>({ _unknown: {} });
  // Snapshots of the last-persisted spec/layout for dirty detection.
  const [lastSavedSpec, setLastSavedSpec] = useState<WorkflowSpec | null>(null);
  const [lastSavedLayout, setLastSavedLayout] = useState<Layout | null>(null);
  // Debug state for cursor-based journal replay.
  const [debug, setDebug] = useState<DebugState>(createDebugState([]));
  // Real API-backed stepping state.
  const [stepped, setStepped] = useState<SteppedRunState>(createSteppedRunState());
  // Undo/redo history
  const [history, setHistory] = useState<HistoryState>(createHistoryState());

  useEffect(() => {
    fetch(`${API}/registry`)
      .then((response) => response.json())
      .then((payload) => {
        const supported = Array.isArray(payload.node_types)
          ? payload.node_types.filter((type: string) => (PALETTE_TYPES as readonly string[]).includes(type))
          : [];
        setRegistry(supported.length ? supported : [...PALETTE_TYPES]);
        setMessage('Ready');
      })
      .catch(() => setMessage('Backend unavailable — editing locally'));
  }, []);

  const selected = nodes.find((node) => node.id === selectedId) ?? null;
  const current = useMemo(() => flowToSpec({ nodes, edges }, spec), [nodes, edges, spec]);

  useEffect(() => {
    const node = nodes.find((item) => item.id === selectedId);
    const cfg = (node?.data.config ?? {}) as Record<string, unknown>;
    const nodeType = node?.data.type ?? '';
    setFormValues(configToForm(nodeType, cfg));
    setConfigText(JSON.stringify(cfg, null, 2));
    setConfigError('');
  }, [selectedId]);

  const selectNode = useCallback((id: string) => {
    setSelectedId(id);
    setNodes((items) => items.map((node) => ({ ...node, selected: node.id === id })));
  }, [setNodes]);

  const nodeTypes = useMemo<NodeTypes>(() => ({
    workflow: (props) => <WorkflowNode {...props} onSelect={selectNode} />,
  }), [selectNode]);

  const refreshFlow = useCallback((nextSpec: WorkflowSpec, nextLayout: Layout = {}) => {
    const flow = specToFlow(nextSpec, nextLayout);
    setNodes(flow.nodes);
    setEdges(flow.edges);
    setSelectedId(null);
    setJournal([]);
    setRunId('');
  }, [setNodes, setEdges]);

  const applyJournal = useCallback((rows: JournalRow[], events?: JournalEvent[]) => {
    setJournal(rows);
    const statuses = nodeStatuses(rows);
    setNodes((items) => items.map((node) => ({
      ...node,
      data: { ...node.data, runStatus: statuses[node.id] ?? 'idle' },
    })));
    if (events && events.length > 0) {
      setDebug(createDebugState(events));
    }
  }, [setNodes]);

  // Record a canvas action in history
  const recordAction = useCallback((action: CanvasAction) => {
    setHistory((prev) => pushAction(prev, action));
  }, []);

  // Buffer for edge removals that may be part of a node deletion cascade.
  // React Flow fires onEdgesChange(remove) BEFORE onNodesChange(remove).
  // We buffer edge removals and only commit them as standalone removeEdge
  // if no corresponding node removal follows in the same event loop tick.
  const pendingEdgeRemovalsRef = useRef<FlowEdge[]>([]);
  const flushTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const flushPendingEdgeRemovals = useCallback(() => {
    const buffered = pendingEdgeRemovalsRef.current;
    if (buffered.length > 0) {
      for (const edge of buffered) {
        recordAction({ type: 'removeEdge', edge });
      }
      pendingEdgeRemovalsRef.current = [];
    }
    flushTimerRef.current = null;
  }, [recordAction]);

  // Wrapped onNodesChange: intercepts position/remove changes for history
  const handleNodesChange = useCallback((changes: NodeChange<FlowNode>[]) => {
    const prevNodes = nodes;
    const prevEdges = edges;
    const nextNodes = applyNodeChanges(changes, prevNodes);
    const hasRemove = changes.some((c) => c.type === 'remove');
    const hasPosition = changes.some((c) => c.type === 'position');

    if (hasRemove) {
      // Cancel any pending edge-only flush — we'll absorb those edges into removeNode
      if (flushTimerRef.current !== null) {
        clearTimeout(flushTimerRef.current);
        flushTimerRef.current = null;
      }
      const bufferedEdges = pendingEdgeRemovalsRef.current;
      pendingEdgeRemovalsRef.current = [];

      // Build the set of removed node IDs
      const removedNodeIds = new Set<string>();
      for (const c of changes) {
        if (c.type === 'remove') removedNodeIds.add(c.id);
      }

      // Merge buffered edge removals into the connectedEdges of removeNode actions
      const actions = extractNodeChanges(prevNodes, nextNodes, prevEdges, edges);
      for (const action of actions) {
        if (action.type === 'removeNode') {
          // Add any buffered edges that connect to this node
          const extra = bufferedEdges.filter(
            (e) => e.source === action.node.id || e.target === action.node.id,
          );
          // Deduplicate with already-captured connectedEdges
          const existingIds = new Set(action.connectedEdges.map((e) => e.id));
          for (const e of extra) {
            if (!existingIds.has(e.id)) {
              action.connectedEdges.push(e);
            }
          }
        }
        recordAction(action);
      }

      // Any remaining buffered edges not absorbed by a node removal are standalone
      const absorbedIds = new Set<string>();
      for (const action of actions) {
        if (action.type === 'removeNode') {
          for (const e of action.connectedEdges) absorbedIds.add(e.id);
        }
      }
      for (const e of bufferedEdges) {
        if (!absorbedIds.has(e.id)) {
          recordAction({ type: 'removeEdge', edge: e });
        }
      }
    } else if (hasPosition) {
      const actions = extractNodeChanges(prevNodes, nextNodes, prevEdges, edges);
      for (const action of actions) {
        recordAction(action);
      }
    }
    setNodes(nextNodes);
  }, [nodes, edges, setNodes, recordAction]);

  // Wrapped onEdgesChange: intercepts remove changes for history
  const handleEdgesChange = useCallback((changes: EdgeChange<FlowEdge>[]) => {
    const prevEdges = edges;
    const nextEdges = applyEdgeChanges(changes, prevEdges);
    const hasRemove = changes.some((c) => c.type === 'remove');
    if (hasRemove) {
      // Buffer removed edges — they may be part of a node deletion cascade
      const removedEdges = prevEdges.filter((e) => !nextEdges.some((ne) => ne.id === e.id));
      pendingEdgeRemovalsRef.current = [...pendingEdgeRemovalsRef.current, ...removedEdges];
      // Schedule a flush: if no node removal follows in this tick, these are standalone
      if (flushTimerRef.current !== null) {
        clearTimeout(flushTimerRef.current);
      }
      flushTimerRef.current = setTimeout(flushPendingEdgeRemovals, 0);
    }
    setEdges(nextEdges);
  }, [edges, setEdges, flushPendingEdgeRemovals]);

  // Resync the properties panel after undo/redo changes the canvas
  const resyncPanel = useCallback((nextNodes: FlowNode[], nextEdges: FlowEdge[]) => {
    // If selected node no longer exists, clear selection
    if (selectedId && !nextNodes.some((n) => n.id === selectedId)) {
      setSelectedId(null);
      setFormValues({ _unknown: {} });
      setConfigText('{}');
      setConfigError('');
      return;
    }
    // Re-derive form/config for the currently selected node
    if (selectedId) {
      const node = nextNodes.find((n) => n.id === selectedId);
      if (node) {
        const cfg = (node.data.config ?? {}) as Record<string, unknown>;
        const nodeType = node.data.type ?? '';
        setFormValues(configToForm(nodeType, cfg));
        setConfigText(JSON.stringify(cfg, null, 2));
        setConfigError('');
      }
    }
    // Sync spec.entry if it references a renamed/removed node
    setSpec((prev) => {
      if (prev.entry && !nextNodes.some((n) => n.id === prev.entry)) {
        return { ...prev, entry: '' };
      }
      return prev;
    });
  }, [selectedId]);

  // Undo handler
  const handleUndo = useCallback(() => {
    setHistory((prev) => {
      const result = undo(prev, { nodes, edges });
      if (result.state === prev) return prev;
      setNodes(result.canvas.nodes);
      setEdges(result.canvas.edges);
      resyncPanel(result.canvas.nodes, result.canvas.edges);
      return result.state;
    });
  }, [nodes, edges, setNodes, setEdges, resyncPanel]);

  // Redo handler
  const handleRedo = useCallback(() => {
    setHistory((prev) => {
      const result = redo(prev, { nodes, edges });
      if (result.state === prev) return prev;
      setNodes(result.canvas.nodes);
      setEdges(result.canvas.edges);
      resyncPanel(result.canvas.nodes, result.canvas.edges);
      return result.state;
    });
  }, [nodes, edges, setNodes, setEdges, resyncPanel]);

  // Keyboard shortcuts for undo/redo
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (!mod) return;
      // Skip when focus is in an input/textarea/select
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.key === 'z' && !e.shiftKey) {
        e.preventDefault();
        handleUndo();
      } else if ((e.key === 'z' && e.shiftKey) || e.key === 'y') {
        e.preventDefault();
        handleRedo();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [handleUndo, handleRedo]);

  const onConnect = useCallback((connection: Connection) => {
    setEdges((items) => {
      const next = addEdge({ ...connection, type: 'smoothstep', kind: 'flow' }, items);
      const newEdge = next.find((e) => !items.some((old) => old.id === e.id));
      if (newEdge) recordAction({ type: 'addEdge', edge: newEdge as FlowEdge });
      return next;
    });
  }, [setEdges, recordAction]);

  const updateNode = (field: 'id' | 'type', value: string) => {
    if (!selectedId) return;
    const oldId = selectedId;
    const beforeNode = nodes.find((n) => n.id === oldId);
    if (!beforeNode) return;
    const afterNode: FlowNode = {
      ...beforeNode,
      id: field === 'id' ? value : beforeNode.id,
      data: { ...beforeNode.data, [field]: value },
    };
    // Record edge updates for id renames
    const edgeUpdates: { oldEdge: FlowEdge; newEdge: FlowEdge }[] = [];
    if (field === 'id') {
      for (const edge of edges) {
        if (edge.source === oldId || edge.target === oldId) {
          edgeUpdates.push({
            oldEdge: edge,
            newEdge: {
              ...edge,
              source: edge.source === oldId ? value : edge.source,
              target: edge.target === oldId ? value : edge.target,
            },
          });
        }
      }
    }
    recordAction({ type: 'updateNode', nodeId: oldId, before: beforeNode, after: afterNode, edgeUpdates: edgeUpdates.length ? edgeUpdates : undefined });
    setNodes((items) => items.map((node) => node.id === oldId ? afterNode : node));
    if (field === 'id') {
      setEdges((items) => items.map((edge) => ({
        ...edge,
        source: edge.source === oldId ? value : edge.source,
        target: edge.target === oldId ? value : edge.target,
      })));
      setSpec((previous) => ({ ...previous, entry: previous.entry === oldId ? value : previous.entry }));
      setSelectedId(value);
    }
    if (field === 'type') {
      // Re-derive form for the new type from current config
      const cfg = (nodes.find((n) => n.id === selectedId)?.data.config ?? {}) as Record<string, unknown>;
      const newForm = syncFormForTypeChange(value, cfg, formValues);
      setFormValues(newForm);
      setConfigText(JSON.stringify(formToConfig(value, newForm), null, 2));
    }
  };

  const applyConfig = () => {
    if (!selectedId) return;
    const beforeNode = nodes.find((n) => n.id === selectedId);
    if (!beforeNode) return;
    const nodeType = beforeNode.data.type ?? '';
    const result = parseConfigEdit(nodeType, configText, formValues);
    if (!result.ok) {
      setConfigError(result.error);
      return;
    }
    setFormValues(result.form);
    const nextConfig = formToConfig(nodeType, result.form);
    const afterNode: FlowNode = { ...beforeNode, data: { ...beforeNode.data, config: nextConfig } };
    recordAction({ type: 'updateNode', nodeId: selectedId, before: beforeNode, after: afterNode });
    setNodes((items) => items.map((node) => node.id === selectedId ? afterNode : node));
    setConfigError('');
    setMessage('Config applied');
  };

  const updateFormField = (key: string, value: unknown) => {
    if (!selectedId) return;
    const beforeNode = nodes.find((n) => n.id === selectedId);
    if (!beforeNode) return;
    const nodeType = beforeNode.data.type ?? '';
    const nextForm = { ...formValues, [key]: value };
    setFormValues(nextForm);
    const nextConfig = formToConfig(nodeType, nextForm);
    setConfigText(JSON.stringify(nextConfig, null, 2));
    const afterNode: FlowNode = { ...beforeNode, data: { ...beforeNode.data, config: nextConfig } };
    recordAction({ type: 'updateNode', nodeId: selectedId, before: beforeNode, after: afterNode });
    setNodes((items) => items.map((node) => node.id === selectedId ? afterNode : node));
  };

  const addNode = (type: string) => {
    let index = nodes.length + 1;
    let id = `${type}-${index}`;
    while (nodes.some((node) => node.id === id)) {
      index += 1;
      id = `${type}-${index}`;
    }
    const node: FlowNode = {
      id,
      type: 'workflow',
      position: { x: 80 + (index % 4) * 220, y: 80 + Math.floor(index / 4) * 140 },
      data: { id, type, config: {} },
      selected: true,
    };
    setNodes((items) => [...items.map((item) => ({ ...item, selected: false })), node]);
    recordAction({ type: 'addNode', node });
    setSelectedId(id);
  };

  // Auto-layout using deterministic topological sort
  const autoLayout = useCallback(() => {
    const input: LayoutInput = {
      nodes: nodes.map((n) => ({ id: n.id, type: n.data.type })),
      edges: edges.map((e) => ({ source: e.source, target: e.target })),
    };
    const positions = computeLayout(input);
    // Record moveNode for each node that actually changes position
    for (const n of nodes) {
      const newPos = positions[n.id];
      if (newPos && (newPos.x !== n.position.x || newPos.y !== n.position.y)) {
        recordAction({ type: 'moveNode', nodeId: n.id, from: { ...n.position }, to: { ...newPos } });
      }
    }
    setNodes((items) => items.map((n) => ({
      ...n,
      position: positions[n.id] ?? n.position,
    })));
    setTimeout(() => fitView({ padding: 0.2, duration: 200 }), 50);
  }, [nodes, edges, setNodes, fitView, recordAction]);

  const templates = useMemo(() => listTemplates(), []);

  const applyTemplate = (id: string) => {
    const dirty = isCanvasDirty(current.spec, current.layout, lastSavedSpec, lastSavedLayout);
    if (dirty) {
      const ok = window.confirm('Loading a template will discard unsaved canvas changes. Continue?');
      if (!ok) return;
    }
    const result = loadTemplate(id, { isDirty: false });
    if (!result) return;
    setSpec(result.spec);
    setLayout(result.layout);
    refreshFlow(result.spec, result.layout);
    setSid(null);
    // Snapshot the loaded template so switching templates without edits is clean.
    setLastSavedSpec(structuredClone(result.spec));
    setLastSavedLayout(structuredClone(result.layout));
    setMessage(`Loaded template: ${result.spec.name}`);
  };

  const persist = useCallback(async () => {
    const body = { spec: current.spec, layout: current.layout };
    const response = await fetch(sid ? `${API}/specs/${sid}` : `${API}/specs`, {
      method: sid ? 'PUT' : 'POST', headers: jsonHeaders, body: JSON.stringify(body),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || 'Save failed');
    const id = payload.id || sid;
    setSid(id);
    setSpec(current.spec);
    setLayout(current.layout);
    // Snapshot the persisted state so isCanvasDirty can detect post-save edits.
    setLastSavedSpec(structuredClone(current.spec));
    setLastSavedLayout(structuredClone(current.layout));
    setMessage(`Saved ${payload.hash || ''}`);
    return id as string | null;
  }, [current, sid]);

  const save = () => {
    persist().catch((error) => setMessage(error instanceof Error ? error.message : 'Save failed'));
  };

  const validate = async () => {
    try {
      const response = await fetch(`${API}/validate`, {
        method: 'POST', headers: jsonHeaders,
        body: JSON.stringify({ spec: current.spec, layout: current.layout }),
      });
      const payload = await response.json();
      setMessage(payload.valid
        ? '✓ Valid workflow'
        : `✗ ${payload.issues?.map((issue: { message: string }) => issue.message).join('; ') || 'Invalid'}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Validate failed');
    }
  };

  const importCode = async () => {
    try {
      const payload = await importBuilderSource(source);
      setSpec(payload.spec);
      setLayout(payload.layout || {});
      refreshFlow(payload.spec, payload.layout || {});
      setSid(payload.id);
      // Snapshot imported content so dirty detection starts from the import baseline.
      setLastSavedSpec(structuredClone(payload.spec));
      setLastSavedLayout(structuredClone(payload.layout || {}));
      const warnings = payload.report?.warnings?.length ?? 0;
      setMessage(`Imported ${payload.spec.nodes.length} nodes / ${payload.spec.edges?.length ?? 0} edges${warnings ? ` (${warnings} warnings)` : ''}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Import failed');
    }
  };

  const exportCode = async () => {
    try {
      const script = await exportWorkflow(current.spec);
      setSource(script);
      downloadText(`${current.spec.name || 'workflow'}.py`, script);
      setMessage('Exported script');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Export failed');
    }
  };

  const loadApprovals = useCallback(async () => {
    try {
      setApprovals(await listApprovals());
    } catch {
      setApprovals([]);
    }
  }, []);

  const runWorkflow = async () => {
    try {
      const id = sid ?? await persist();
      if (!id) throw new Error('Save the workflow before running');
      // Full run resets stepped debug state but preserves user-set breakpoints.
      setStepped((prev) => resetSteppedState(prev));
      const run = await startRun(id);
      setRunId(run.id);
      applyJournal(journalRows(run), run.events);
      setMessage(`Run ${run.status}${run.stop_reason ? `: ${run.stop_reason}` : ''}`);
      await loadApprovals();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Run failed');
    }
  };

  const loadJournal = async () => {
    if (!runId) {
      setMessage('Enter a run ID');
      return;
    }
    try {
      const run = await replayRun(runId);
      applyJournal(journalRows(run), run.events);
      setMessage(`Replayed ${run.events?.length ?? 0} events (${run.status})`);
      await loadApprovals();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Replay failed');
    }
  };

  const decide = async (approvalId: string, decision: 'approve' | 'reject') => {
    try {
      await decideApproval(approvalId, decision);
      await loadApprovals();
      setMessage(`Approval ${decision}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Approval failed');
    }
  };

  // Real API-backed stepping handlers
  const handleStepForward = async () => {
    if (!stepped.runId) return;
    try {
      const response = await stepRun(stepped.runId);
      setStepped((prev) => updateSteppedState(prev, response));
      applyJournal(journalRows(response), response.events);
      // Reset cursor to latest event after stepping
      setDebug((prev) => cursorToLatest(prev));
      setMessage(`Step → ${response.status}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Step failed');
    }
  };
  const handleResume = async () => {
    if (!stepped.runId) return;
    try {
      const response = await resumeRun(stepped.runId);
      setStepped((prev) => updateSteppedState(prev, response));
      applyJournal(journalRows(response), response.events);
      // Reset cursor to latest event after resuming
      setDebug((prev) => cursorToLatest(prev));
      setMessage(`Resumed → ${response.status}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Resume failed');
    }
  };
  const handleToggleBreakpoint = (nodeId: string) => {
    setStepped((prev) => toggleSteppedBreakpoint(prev, nodeId));
  };
  // Start a stepped run (replaces the old "Run saved workflow" for debug mode)
  const runSteppedWorkflow = async () => {
    try {
      const id = sid ?? await persist();
      if (!id) throw new Error('Save the workflow before running');
      const bpList = Array.from(stepped.breakpoints);
      const response = await startSteppedRun(id, {}, bpList);
      setRunId(response.id);
      setStepped((prev) => updateSteppedState(prev, response));
      applyJournal(journalRows(response), response.events);
      setMessage(`Stepped run ${response.status}${response.stop_reason ? `: ${response.stop_reason}` : ''}`);
      await loadApprovals();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Stepped run failed');
    }
  };

  // Cursor replay handlers — all use applyCursorView for unified path
  const debugStepForward = () => {
    setDebug((prev) => {
      const next = stepForward(prev);
      if (next.cursor !== prev.cursor) {
        const view = applyCursorView(prev, next);
        applyJournal(view.rows);
        return view.debug;
      }
      return prev;
    });
  };
  const debugStepBackward = () => {
    setDebug((prev) => {
      const next = stepBackward(prev);
      const view = applyCursorView(prev, next);
      applyJournal(view.rows);
      return view.debug;
    });
  };
  const handleRangeCursorChange = (position: number) => {
    setDebug((prev) => {
      const next = setCursor(prev, position);
      if (next === prev) return prev;
      const view = applyCursorView(prev, next);
      applyJournal(view.rows);
      return view.debug;
    });
  };

  // Unified I/O: stepped mode uses backend response; cursor mode uses debug cursor
  const { nodeId: debugNodeId, inputs: debugInputs, outputs: debugOutputs } = activeDebugIO(debug, stepped);

  const propertyTypes = selected
    ? Array.from(new Set([...PALETTE_TYPES, selected.data.type]))
    : [...PALETTE_TYPES];

  return (
    <main>
      <header>
        <h1>LOOM Studio</h1>
        <span className="status" role="status" aria-live="polite">{message}</span>
        <button type="button" onClick={validate}>Validate</button>
        <button type="button" onClick={save}>Save</button>
        <button type="button" onClick={exportCode}>Export</button>
      </header>
      <section className="workspace">
        <aside className="palette" aria-label="Node palette and Builder import">
          <h2>Nodes</h2>
          {registry.map((type) => (
            <button key={type} type="button" onClick={() => addNode(type)}>＋ {type}</button>
          ))}
          <hr />
          <h2>Templates</h2>
          {templates.map((tpl) => (
            <button key={tpl.id} type="button" onClick={() => applyTemplate(tpl.id)} title={tpl.description}>
              📋 {tpl.label}
            </button>
          ))}
          <hr />
          <h2><label htmlFor="builder-source">Builder import</label></h2>
          <textarea id="builder-source" value={source} onChange={(event) => setSource(event.target.value)} />
          <button type="button" onClick={importCode}>Import code</button>
          <button type="button" onClick={exportCode}>Export script</button>
        </aside>
        <div className="canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={handleNodesChange}
            onEdgesChange={handleEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => selectNode(node.id)}
            onSelectionChange={({ nodes: selectedNodes }) => setSelectedId(selectedNodes[0]?.id ?? null)}
            fitView
          >
            <Background />
            <Controls />
            <MiniMap nodeColor={miniMapNodeColor} maskColor="rgba(0,0,0,0.08)" />
          </ReactFlow>
          <div className="canvas-actions">
            <button type="button" onClick={autoLayout} title="Auto layout">⊞ Layout</button>
            <button type="button" onClick={() => fitView({ padding: 0.2, duration: 200 })} title="Fit view">⊡ Fit</button>
            <button type="button" onClick={handleUndo} disabled={!history.canUndo} title="Undo (Ctrl+Z)">↩ Undo</button>
            <button type="button" onClick={handleRedo} disabled={!history.canRedo} title="Redo (Ctrl+Shift+Z)">↪ Redo</button>
          </div>
        </div>
        <aside className="panel">
          <h2 id="properties-title">Properties</h2>
          {selected ? (
            <form aria-labelledby="properties-title" onSubmit={(event) => { event.preventDefault(); save(); }}>
              <label htmlFor="node-id">ID</label>
              <input id="node-id" value={selected.data.id} onChange={(event) => updateNode('id', event.target.value)} />
              <label htmlFor="node-type">Type</label>
              <select id="node-type" value={selected.data.type} onChange={(event) => updateNode('type', event.target.value)}>
                {propertyTypes.map((type) => <option key={type} value={type}>{type}</option>)}
              </select>
              {(NODE_FIELDS[selected.data.type] ?? []).map((field) => {
                const val = formValues[field.key] ?? '';
                const displayValue = field.type === 'json' && typeof val === 'object' && val !== null
                  ? JSON.stringify(val, null, 2)
                  : field.type === 'bool_or_text' && typeof val === 'boolean'
                    ? String(val)
                    : String(val ?? '');
                // `bool_or_text` inputs are plain text, so only the previous
                // value tells `true` (boolean) from `"true"` (string).
                const handleFieldInput = (raw: string) => {
                  const nextForm = applyFieldInput(selected.data.type, formValues, field.key, raw);
                  updateFormField(field.key, nextForm[field.key]);
                };
                return (
                  <div key={field.key} className="config-field">
                    <label htmlFor={`cfg-${field.key}`}>{field.label}</label>
                    {field.type === 'select' ? (
                      <select
                        id={`cfg-${field.key}`}
                        value={displayValue}
                        onChange={(e) => updateFormField(field.key, e.target.value)}
                      >
                        <option value="">—</option>
                        {(field.options ?? []).map((opt) => (
                          <option key={opt} value={opt}>{opt}</option>
                        ))}
                      </select>
                    ) : field.type === 'textarea' || field.type === 'json' ? (
                      <textarea
                        id={`cfg-${field.key}`}
                        value={displayValue}
                        onChange={(e) => updateFormField(field.key, e.target.value)}
                        placeholder={field.hint}
                        rows={field.type === 'json' ? 3 : 2}
                      />
                    ) : (
                      <input
                        id={`cfg-${field.key}`}
                        type={field.type === 'number' ? 'number' : 'text'}
                        value={displayValue}
                        onChange={(e) => handleFieldInput(e.target.value)}
                        placeholder={field.hint}
                      />
                    )}
                  </div>
                );
              })}
              <label htmlFor="node-config">Config (JSON)</label>
              <textarea
                id="node-config"
                value={configText}
                onChange={(event) => setConfigText(event.target.value)}
                onBlur={applyConfig}
                aria-invalid={configError ? true : undefined}
                aria-describedby={configError ? 'config-error' : undefined}
              />
              {configError ? <p id="config-error" className="error" role="alert">{configError}</p> : null}
              <button type="button" onClick={applyConfig}>Apply config</button>
              <button type="submit">Save changes</button>
              <div className="breakpoint-panel">
                <label className="breakpoint-label">
                  <input
                    type="checkbox"
                    checked={stepped.breakpoints.has(selected.data.id)}
                    onChange={() => handleToggleBreakpoint(selected.data.id)}
                  />
                  <span className="breakpoint-indicator" aria-hidden="true">●</span>
                  Breakpoint (next stepped run only)
                </label>
              </div>
            </form>
          ) : <p>Select a node to edit it.</p>}
          <section className="journal-panel" aria-labelledby="journal-title">
            <h2 id="journal-title">Journal &amp; Debug</h2>
            <label htmlFor="run-id">Run ID</label>
            <input id="run-id" value={runId} onChange={(event) => setRunId(event.target.value)} />
            <div className="journal-actions">
              <button type="button" onClick={runWorkflow}>Run full</button>
              <button type="button" onClick={runSteppedWorkflow}>Step mode</button>
              <button type="button" onClick={loadJournal}>Replay</button>
            </div>
            {/* Real API-backed stepping controls */}
            {stepped.runId && stepped.isPaused && (
              <div className="debug-controls" role="toolbar" aria-label="Debug stepping controls">
                <span className="debug-cursor" aria-live="polite">
                  Status: <strong>{stepped.status}</strong>
                  {stepped.status === 'breakpoint' && <strong className="debug-paused"> ⏸ Breakpoint</strong>}
                </span>
                <button type="button" onClick={handleStepForward}>Step ▶</button>
                <button type="button" className="debug-resume" onClick={handleResume}>▶ Resume all</button>
              </div>
            )}
            {/* Cursor replay controls for historical journal viewing */}
            {shouldShowCursorControls(debug, stepped) && (
              <div className="debug-controls" role="toolbar" aria-label="Cursor replay controls">
                <button type="button" onClick={debugStepBackward} disabled={debug.cursor <= -1} aria-label="Step backward">◀ Prev</button>
                <span className="debug-cursor" aria-live="polite">{debug.cursor + 1} / {debug.events.length}</span>
                <button type="button" onClick={debugStepForward} disabled={debug.cursor >= debug.events.length - 1} aria-label="Step forward">Next ▶</button>
                <input
                  type="range"
                  className="debug-range"
                  min={0}
                  max={Math.max(0, debug.events.length - 1)}
                  value={Math.max(0, debug.cursor)}
                  onChange={(e) => handleRangeCursorChange(Number(e.target.value))}
                  aria-label="Journal cursor position"
                />
              </div>
            )}
            <ol className="journal">
              {journal.map((row, index) => (
                <li key={`${row.nodeId}-${row.seq ?? index}`}>
                  <button
                    type="button"
                    className={`journal-row status-${row.status}${row.approval ? ' approval' : ''}${stepped.breakpoints.has(row.nodeId) ? ' has-breakpoint' : ''}`}
                    aria-current={row.status === 'running' || row.status === 'retry' ? 'step' : undefined}
                    onClick={() => row.nodeId && selectNode(row.nodeId)}
                  >
                    <strong>{row.nodeId || 'run'}</strong>
                    <span>{row.status}</span>
                    <small>{row.message}</small>
                    {row.approval ? <em>Approval paused</em> : null}
                    {row.nodeId && (
                      <button
                        type="button"
                        className={`breakpoint-toggle${stepped.breakpoints.has(row.nodeId) ? ' active' : ''}`}
                        title={stepped.breakpoints.has(row.nodeId) ? 'Remove breakpoint (takes effect on next stepped run)' : 'Set breakpoint (takes effect on next stepped run only)'}
                        aria-pressed={stepped.breakpoints.has(row.nodeId)}
                        onClick={(e) => { e.stopPropagation(); handleToggleBreakpoint(row.nodeId); }}
                      >●</button>
                    )}
                  </button>
                </li>
              ))}
            </ol>
            {debugNodeId && (
              <details className="debug-io" open>
                <summary>Node I/O: <strong>{debugNodeId}</strong></summary>
                <div className="debug-io-section">
                  <h4>Inputs</h4>
                  <pre>{Object.keys(debugInputs).length ? JSON.stringify(debugInputs, null, 2) : '(none)'}</pre>
                </div>
                <div className="debug-io-section">
                  <h4>Outputs</h4>
                  <pre>{Object.keys(debugOutputs).length ? JSON.stringify(debugOutputs, null, 2) : '(none)'}</pre>
                </div>
              </details>
            )}
            {approvals.length ? (
              <div className="approvals">
                <h3>Pending approvals</h3>
                {approvals.map((approval) => (
                  <div className="approval-item" key={approval.id}>
                    <span>{approval.prompt || approval.run_id}</span>
                    <button type="button" onClick={() => decide(approval.id, 'approve')}>Approve</button>
                    <button type="button" onClick={() => decide(approval.id, 'reject')}>Reject</button>
                  </div>
                ))}
              </div>
            ) : null}
          </section>
          <details>
            <summary>Spec preview</summary>
            <pre>{JSON.stringify(current.spec, null, 2)}</pre>
          </details>
        </aside>
      </section>
    </main>
  );
}

function App() {
  return (
    <ReactFlowProvider>
      <AppInner />
    </ReactFlowProvider>
  );
}

export default App;
