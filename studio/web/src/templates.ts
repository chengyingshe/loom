/**
 * Template registry for LOOM Studio.
 *
 * Each template is a pre-built WorkflowSpec with layout, ready to load into
 * the canvas. Templates only use node types and fields recognised by the
 * backend nodes.py / validate.py.
 */

import type { Layout, WorkflowSpec } from './converter';

// --- Template JSON imports (Vite resolves .json imports at build time) ------

import researchSpec from './templates/research.json';
import approvalLoopSpec from './templates/approval-loop.json';
import dataPipelineSpec from './templates/data-pipeline.json';
import loopRetrySpec from './templates/loop-retry.json';

// --- Public types -----------------------------------------------------------

export interface TemplateEntry {
  id: string;
  label: string;
  description: string;
  spec: WorkflowSpec;
  layout: Layout;
}

export interface LoadOptions {
  /** Return true when the caller is happy to discard unsaved canvas state. */
  canDiscard?: () => boolean;
}

// --- Internal helpers -------------------------------------------------------

/**
 * Generate a simple auto-layout for a spec that doesn't ship one.
 * Keeps templates DRY: only the graph matters, positioning is derived.
 */
function autoLayout(spec: WorkflowSpec): Layout {
  const layout: Layout = {};
  (spec.nodes || []).forEach((node, index) => {
    layout[node.id] = { x: 80 + (index % 4) * 240, y: 80 + Math.floor(index / 4) * 160 };
  });
  return layout;
}

function entry(
  id: string,
  label: string,
  description: string,
  raw: Record<string, unknown>,
  explicitLayout?: Layout,
): TemplateEntry {
  const spec = raw as unknown as WorkflowSpec;
  return { id, label, description, spec, layout: explicitLayout ?? autoLayout(spec) };
}

// --- Registry ---------------------------------------------------------------

const REGISTRY: Record<string, TemplateEntry> = {};

function register(e: TemplateEntry): void {
  REGISTRY[e.id] = e;
}

register(entry(
  'research',
  'Research Report',
  'Plan → parallel collect → write → quality gate → human review → publish.',
  researchSpec,
));

register(entry(
  'approval-loop',
  'Approval Loop',
  'Draft → quality gate with retry → human approval → finalize.',
  approvalLoopSpec,
));

register(entry(
  'data-pipeline',
  'Data Pipeline',
  'Extract → parallel transform → validate gate → load.',
  dataPipelineSpec,
));

register(entry(
  'loop-retry',
  'Loop & Retry',
  'Bounded loop with gate-driven retry on failure.',
  loopRetrySpec,
));

// --- Public API -------------------------------------------------------------

/** Ordered list of every registered template id. */
export const TEMPLATE_IDS: string[] = Object.keys(REGISTRY);

/** Return all registered templates in registration order. */
export function listTemplates(): TemplateEntry[] {
  return TEMPLATE_IDS.map((id) => REGISTRY[id]);
}

/** Look up a single template by id. Returns undefined when not found. */
export function getTemplate(id: string): TemplateEntry | undefined {
  return REGISTRY[id];
}

/**
 * Load a template into the caller's canvas.
 *
 * When `options.canDiscard` is provided and returns false the load is aborted
 * and null is returned — this is the "unsaved canvas confirmation" guard.
 */
export function loadTemplate(
  id: string,
  options?: LoadOptions,
): { spec: WorkflowSpec; layout: Layout } | null {
  const tpl = REGISTRY[id];
  if (!tpl) return null;
  if (options?.canDiscard && !options.canDiscard()) return null;
  // Deep-clone so mutations in the canvas never touch the registry copy.
  return {
    spec: structuredClone(tpl.spec),
    layout: structuredClone(tpl.layout),
  };
}
