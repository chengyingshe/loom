import { describe, expect, it } from 'vitest';
import {
  TEMPLATE_IDS,
  getTemplate,
  listTemplates,
  loadTemplate,
  type TemplateEntry,
} from '../src/templates';
import type { WorkflowSpec } from '../src/converter';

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

describe('loadTemplate unsaved canvas confirmation', () => {
  it('returns the template when canDiscard returns true', () => {
    const result = loadTemplate('research', { canDiscard: () => true });
    expect(result).toBeDefined();
    expect(result!.spec.name).toBe(getTemplate('research')!.spec.name);
  });

  it('returns null when canDiscard returns false', () => {
    const result = loadTemplate('research', { canDiscard: () => false });
    expect(result).toBeNull();
  });

  it('loads without options when no guard is needed', () => {
    const result = loadTemplate('data-pipeline');
    expect(result).toBeDefined();
    expect(result!.spec.name).toBeTruthy();
  });
});
