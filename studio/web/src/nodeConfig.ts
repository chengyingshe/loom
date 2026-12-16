/**
 * Node configuration field definitions and form↔config conversion.
 *
 * Each node type has a list of known config fields. Unknown keys are preserved
 * in `_unknown` so they survive round-trips through the structured form.
 */

export type NodeFieldType = 'text' | 'number' | 'json' | 'select' | 'textarea' | 'bool_or_text';

export interface NodeFieldDef {
  key: string;
  label: string;
  type: NodeFieldType;
  /** For select fields, the allowed options. */
  options?: string[];
  /** Placeholder or helper text. */
  hint?: string;
}

export interface FormValues {
  [key: string]: unknown;
  _unknown: Record<string, unknown>;
}

export interface ParseOk {
  ok: true;
  form: FormValues;
}

export interface ParseErr {
  ok: false;
  error: string;
}

export type ParseResult = ParseOk | ParseErr;

// ---------------------------------------------------------------------------
// Field definitions per node type
// ---------------------------------------------------------------------------

const RULE_FIELDS: NodeFieldDef[] = [
  { key: 'fn', label: 'Function', type: 'text', hint: 'Python callable name' },
  { key: 'expr', label: 'Expression', type: 'bool_or_text', hint: 'Boolean expression or literal bool' },
  { key: 'condition', label: 'Condition', type: 'bool_or_text', hint: 'Condition string or boolean' },
];

const LLM_FIELDS: NodeFieldDef[] = [
  { key: 'model', label: 'Model', type: 'json', hint: '{ "name": "...", "provider": "..." }' },
  { key: 'prompt', label: 'Prompt', type: 'json', hint: '{ "system": "...", "user": "..." }' },
  { key: 'output_schema', label: 'Output schema', type: 'json', hint: 'JSON Schema object' },
  { key: 'temperature', label: 'Temperature', type: 'number' },
  { key: 'max_tokens', label: 'Max tokens', type: 'number' },
  { key: 'structured_retries', label: 'Structured retries', type: 'number' },
];

const AGENT_FIELDS: NodeFieldDef[] = [
  { key: 'preset', label: 'Preset', type: 'text', hint: 'Agent preset name' },
  { key: 'agent_ref', label: 'Agent ref', type: 'text', hint: 'Agent reference ID' },
  { key: 'task', label: 'Task', type: 'json', hint: 'ValueRef / ConstRef' },
  { key: 'tools', label: 'Tools', type: 'json', hint: 'List of tool names' },
  { key: 'output_schema', label: 'Output schema', type: 'json', hint: 'JSON Schema object' },
];

const GATE_FIELDS: NodeFieldDef[] = [
  { key: 'checks', label: 'Checks', type: 'json', hint: 'Array of GateCheck objects' },
  { key: 'on_fail', label: 'On fail', type: 'select', options: ['fail', 'retry', 'fallback'] },
  { key: 'max_retries', label: 'Max retries', type: 'number' },
  { key: 'fallback', label: 'Fallback', type: 'json', hint: 'Fallback value' },
];

const HUMAN_FIELDS: NodeFieldDef[] = [
  { key: 'prompt', label: 'Prompt', type: 'textarea', hint: 'Human prompt text' },
  { key: 'form', label: 'Form', type: 'json', hint: 'Form definition object' },
  { key: 'assignee', label: 'Assignee', type: 'text' },
  { key: 'expires_s', label: 'Expires (s)', type: 'number' },
  { key: 'show', label: 'Show', type: 'json', hint: 'List of fields to show' },
];

const PARALLEL_FIELDS: NodeFieldDef[] = [
  { key: 'join', label: 'Join', type: 'select', options: ['all', 'any', 'quorum'] },
  { key: 'quorum', label: 'Quorum', type: 'number', hint: 'Required when join=quorum' },
];

const LOOP_FIELDS: NodeFieldDef[] = [
  { key: 'body', label: 'Body', type: 'json', hint: 'Sub-workflow body or ref' },
  { key: 'max_rounds', label: 'Max rounds', type: 'number' },
  { key: 'until', label: 'Until', type: 'text', hint: 'Termination condition expression' },
  { key: 'carry', label: 'Carry', type: 'json', hint: 'List of carried variable names' },
];

// branch has no dedicated Config in backend — empty field list
const BRANCH_FIELDS: NodeFieldDef[] = [];

export const NODE_FIELDS: Record<string, NodeFieldDef[]> = {
  rule: RULE_FIELDS,
  llm: LLM_FIELDS,
  agent: AGENT_FIELDS,
  gate: GATE_FIELDS,
  human: HUMAN_FIELDS,
  branch: BRANCH_FIELDS,
  parallel: PARALLEL_FIELDS,
  loop: LOOP_FIELDS,
};

// ---------------------------------------------------------------------------
// Conversion helpers
// ---------------------------------------------------------------------------

function defaultValueForType(type: NodeFieldType): unknown {
  switch (type) {
    case 'number': return '';
    case 'json': return '';
    case 'select': return '';
    case 'textarea': return '';
    case 'bool_or_text': return '';
    case 'text': default: return '';
  }
}

/**
 * Convert a raw config object into flat form values.
 * Known fields are extracted by key; everything else goes into `_unknown`.
 */
export function configToForm(nodeType: string, config: Record<string, unknown> | null | undefined): FormValues {
  const fields = NODE_FIELDS[nodeType] ?? [];
  const knownKeys = new Set(fields.map((f) => f.key));
  const form: FormValues = { _unknown: {} };

  for (const field of fields) {
    const raw = config?.[field.key];
    if (raw === undefined || raw === null) {
      form[field.key] = defaultValueForType(field.type);
    } else if (field.type === 'json') {
      // Store complex values as-is; the textarea will JSON.stringify them
      form[field.key] = raw;
    } else if (field.type === 'number') {
      form[field.key] = typeof raw === 'number' ? raw : String(raw);
    } else if (field.type === 'bool_or_text') {
      // Preserve booleans as-is; convert other types to string
      form[field.key] = typeof raw === 'boolean' ? raw : String(raw);
    } else {
      form[field.key] = String(raw);
    }
  }

  // Collect unknown keys
  if (config && typeof config === 'object') {
    for (const [key, value] of Object.entries(config)) {
      if (!knownKeys.has(key)) {
        form._unknown[key] = value;
      }
    }
  }

  return form;
}

/**
 * Convert form values back to a config object.
 * Empty strings are omitted. `_unknown` keys are merged back in.
 */
export function formToConfig(nodeType: string, form: FormValues): Record<string, unknown> {
  const fields = NODE_FIELDS[nodeType] ?? [];
  const config: Record<string, unknown> = {};

  for (const field of fields) {
    const value = form[field.key];
    if (value === '' || value === undefined || value === null) continue;

    if (field.type === 'json') {
      // If it's already an object/array, use directly; otherwise try to parse
      if (typeof value === 'object' && value !== null) {
        config[field.key] = value;
      } else if (typeof value === 'string') {
        try {
          config[field.key] = JSON.parse(value);
        } catch {
          // Keep as string if not valid JSON
          config[field.key] = value;
        }
      } else {
        config[field.key] = value;
      }
    } else if (field.type === 'number') {
      const num = typeof value === 'number' ? value : Number(value);
      if (!Number.isNaN(num)) {
        config[field.key] = num;
      }
    } else if (field.type === 'bool_or_text') {
      // Booleans pass through; strings stay as strings
      if (typeof value === 'boolean') {
        config[field.key] = value;
      } else if (value !== '') {
        config[field.key] = value;
      }
    } else {
      config[field.key] = value;
    }
  }

  // Merge unknown keys back
  if (form._unknown && typeof form._unknown === 'object') {
    for (const [key, value] of Object.entries(form._unknown)) {
      config[key] = value;
    }
  }

  return config;
}

/**
 * Apply a raw text-input edit to one form field.
 *
 * `bool_or_text` fields render as a plain text input, so the string the user
 * types cannot tell `true` (the boolean) from `"true"` (the string). The
 * disambiguating context is the *previous* value of that field: only when it
 * was already a boolean do the literals `true`/`false` mean the boolean again.
 * Every other case keeps the raw string, so a legitimate string→bool value
 * (e.g. `expr: "true"`) is never silently converted.
 *
 * Returns a new form object; the input form is not mutated.
 */
export function applyFieldInput(
  nodeType: string,
  form: FormValues,
  key: string,
  raw: string,
): FormValues {
  const field = (NODE_FIELDS[nodeType] ?? []).find((f) => f.key === key);
  if (field?.type === 'bool_or_text' && typeof form[key] === 'boolean') {
    if (raw === 'true') return { ...form, [key]: true };
    if (raw === 'false') return { ...form, [key]: false };
  }
  return { ...form, [key]: raw };
}

/**
 * Parse a JSON text edit into form values. Returns an error result if the
 * JSON is invalid or not an object. The previous form is NOT modified on error.
 */
export function parseConfigEdit(
  nodeType: string,
  jsonText: string,
  _previousForm?: FormValues,
): ParseResult {
  let parsed: unknown;
  try {
    parsed = JSON.parse(jsonText);
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : 'Invalid JSON' };
  }

  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    return { ok: false, error: 'Config must be a JSON object' };
  }

  return { ok: true, form: configToForm(nodeType, parsed as Record<string, unknown>) };
}

/**
 * Re-derive form values when a node's type changes. Uses the current config
 * (from the node data) to populate the new type's fields. Unknown keys are
 * derived solely from the config, not from the old form.
 */
export function syncFormForTypeChange(
  newType: string,
  config: Record<string, unknown>,
  _oldForm: FormValues,
): FormValues {
  return configToForm(newType, config);
}
