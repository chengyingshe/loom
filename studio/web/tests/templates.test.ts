import { describe, expect, it } from 'vitest';
import {
  TEMPLATE_IDS,
  getTemplate,
  isCanvasDirty,
  listTemplates,
  loadTemplate,
  type TemplateEntry,
} from '../src/templates';
import type { Layout, WorkflowSpec } from '../src/converter';

describe('template registry', () => {
  it('exposes exactly four template ids', () => {
    expect(TEMPLATE_IDS).toEqual(['research', 'approval-loop', 'data-pipeline', 'loop-retry']);
  });

  it('lists all templates with id, label, and description', () => {
    const entries = listTemplates();
    expect(entries).toHaveLength(4);
    for (const entry of entries) {
      expect(entry.id).toBeTruthy();
      expect(entry.label).toBeTruthy();
      expect(entry.description).toBeTruthy();
    }
  });

  it.each(TEMPLATE_IDS)('getTemplate(%s) returns a valid entry', (id) => {
    const entry = getTemplate(id);
    expect(entry).toBeDefined();
    expect(entry!.id).toBe(id);
    expect(entry!.spec).toBeDefined();
    expect(entry!.layout).toBeDefined();
  });

  it('returns undefined for unknown template id', () => {
    expect(getTemplate('nonexistent')).toBeUndefined();
  });
});

describe('template spec validity', () => {
  it.each(TEMPLATE_IDS)('%s spec has required WorkflowSpec fields', (id) => {
    const spec = getTemplate(id)!.spec as WorkflowSpec;
    expect(spec.spec_version).toBe(1);
    expect(spec.name).toMatch(/^[a-z][a-z0-9_-]{0,63}$/);
    expect(spec.entry).toBeTruthy();
    expect(Array.isArray(spec.nodes)).toBe(true);
    expect(spec.nodes.length).toBeGreaterThan(0);
    expect(Array.isArray(spec.edges)).toBe(true);
    // Entry node must exist in nodes
    const nodeIds = spec.nodes.map((n) => n.id);
    expect(nodeIds).toContain(spec.entry);
  });

  it.each(TEMPLATE_IDS)('%s spec only uses known node types', (id) => {
    const knownTypes = new Set(['rule', 'skill', 'llm', 'agent', 'gate', 'human', 'branch', 'parallel', 'loop', 'subworkflow']);
    const spec = getTemplate(id)!.spec as WorkflowSpec;
    for (const node of spec.nodes) {
      expect(knownTypes.has(node.type), `node ${node.id} has unknown type ${node.type}`).toBe(true);
    }
  });

  it.each(TEMPLATE_IDS)('%s edges reference existing nodes', (id) => {
    const spec = getTemplate(id)!.spec as WorkflowSpec;
    const nodeIds = new Set(spec.nodes.map((n) => n.id));
    for (const edge of spec.edges ?? []) {
      const e = edge as { source: string; target: string };
      expect(nodeIds.has(e.source), `edge source ${e.source} missing`).toBe(true);
      expect(nodeIds.has(e.target), `edge target ${e.target} missing`).toBe(true);
    }
  });

  it.each(TEMPLATE_IDS)('%s layout covers every node', (id) => {
    const entry = getTemplate(id)!;
    const spec = entry.spec as WorkflowSpec;
    const layout = entry.layout;
    for (const node of spec.nodes) {
      expect(layout[node.id], `layout missing for node ${node.id}`).toBeDefined();
      expect(typeof layout[node.id].x).toBe('number');
      expect(typeof layout[node.id].y).toBe('number');
    }
  });
});

// --- isCanvasDirty pure-function tests -------------------------------------

const emptySpec: WorkflowSpec = { spec_version: 1, name: 'untitled', entry: '', nodes: [], edges: [] };
const emptyLayout: Layout = {};

describe('isCanvasDirty', () => {
  it('returns false when current matches persisted exactly', () => {
    expect(isCanvasDirty(emptySpec, emptyLayout, emptySpec, emptyLayout)).toBe(false);
  });

  it('returns false for a freshly loaded template (no persisted state)', () => {
    // When nothing has been persisted yet (both null), canvas is clean.
    expect(isCanvasDirty(emptySpec, emptyLayout, null, null)).toBe(false);
  });

  it('returns true when spec differs from persisted snapshot', () => {
    const current: WorkflowSpec = { ...emptySpec, name: 'modified' };
    expect(isCanvasDirty(current, emptyLayout, emptySpec, emptyLayout)).toBe(true);
  });

  it('returns true when layout differs from persisted snapshot', () => {
    const currentLayout: Layout = { a: { x: 10, y: 20 } };
    expect(isCanvasDirty(emptySpec, currentLayout, emptySpec, emptyLayout)).toBe(true);
  });

  it('returns true when nodes change after save (saved-then-modified scenario)', () => {
    const saved: WorkflowSpec = {
      spec_version: 1, name: 'saved', entry: 'n1',
      nodes: [{ id: 'n1', type: 'rule' }], edges: [],
    };
    const savedLayout: Layout = { n1: { x: 0, y: 0 } };
    // User adds a node after saving
    const modified: WorkflowSpec = {
      ...saved,
      nodes: [...saved.nodes, { id: 'n2', type: 'llm' }],
    };
    const modifiedLayout: Layout = { ...savedLayout, n2: { x: 240, y: 0 } };
    expect(isCanvasDirty(modified, modifiedLayout, saved, savedLayout)).toBe(true);
  });

  it('returns false after re-saving (persisted snapshot updated to match current)', () => {
    const spec: WorkflowSpec = {
      spec_version: 1, name: 'updated', entry: 'n1',
      nodes: [{ id: 'n1', type: 'rule' }], edges: [],
    };
    const layout: Layout = { n1: { x: 0, y: 0 } };
    // After save, persisted === current
    expect(isCanvasDirty(spec, layout, spec, layout)).toBe(false);
  });

  it('detects edge-only changes', () => {
    const base: WorkflowSpec = {
      spec_version: 1, name: 'edges', entry: 'a',
      nodes: [{ id: 'a', type: 'rule' }, { id: 'b', type: 'rule' }],
      edges: [],
    };
    const withEdge: WorkflowSpec = {
      ...base,
      edges: [{ source: 'a', target: 'b' }],
    };
    expect(isCanvasDirty(withEdge, emptyLayout, base, emptyLayout)).toBe(true);
  });

  it('returns false when canvas matches a previously loaded template (no edits)', () => {
    // Simulates: load template A → set lastSaved = A → check dirty before loading B.
    // The canvas still shows A unchanged, so it must NOT be dirty.
    const loadedSpec = getTemplate('research')!.spec;
    const loadedLayout = getTemplate('research')!.layout;
    expect(isCanvasDirty(loadedSpec, loadedLayout, loadedSpec, loadedLayout)).toBe(false);
  });

  it('returns true when canvas was modified after loading a template', () => {
    // Load template → snapshot → user edits → dirty.
    const loadedSpec = getTemplate('data-pipeline')!.spec;
    const loadedLayout = getTemplate('data-pipeline')!.layout;
    const editedSpec: WorkflowSpec = { ...loadedSpec, description: 'user changed this' };
    expect(isCanvasDirty(editedSpec, loadedLayout, loadedSpec, loadedLayout)).toBe(true);
  });
});

// --- loadTemplate with isDirty guard ----------------------------------------

describe('loadTemplate dirty guard', () => {
  it('returns the template when isDirty is false', () => {
    const result = loadTemplate('research', { isDirty: false });
    expect(result).toBeDefined();
    expect(result!.spec.name).toBe(getTemplate('research')!.spec.name);
  });

  it('returns null when isDirty is true (user cancelled confirm)', () => {
    const result = loadTemplate('research', { isDirty: true });
    expect(result).toBeNull();
  });

  it('loads without options when no guard is needed', () => {
    const result = loadTemplate('data-pipeline');
    expect(result).toBeDefined();
    expect(result!.spec.name).toBeTruthy();
  });

  it('returns null for unknown template id regardless of dirty state', () => {
    expect(loadTemplate('nonexistent', { isDirty: false })).toBeNull();
  });

  it('returns deep clones so registry entries are not mutated', () => {
    const a = loadTemplate('research');
    const b = loadTemplate('research');
    expect(a).not.toBe(b);
    expect(a!.spec).not.toBe(b!.spec);
    expect(a!.spec).toEqual(b!.spec);
  });
});
