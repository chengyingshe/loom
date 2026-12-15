import { describe, expect, it } from 'vitest';
import {
  NODE_FIELDS,
  applyFieldInput,
  configToForm,
  formToConfig,
  parseConfigEdit,
  syncFormForTypeChange,
  type NodeFieldType,
} from '../src/nodeConfig';

describe('nodeConfig field definitions', () => {
  const types = ['rule', 'llm', 'agent', 'gate', 'human', 'branch', 'parallel', 'loop'] as const;

  for (const type of types) {
    it(`defines fields for ${type}`, () => {
      const fields = NODE_FIELDS[type];
      expect(fields).toBeDefined();
      if (type === 'branch') {
        // branch has no dedicated config in backend
        expect(fields.length).toBe(0);
      } else {
        expect(fields.length).toBeGreaterThan(0);
      }
      for (const field of fields) {
        expect(field.key).toBeTruthy();
        expect(['text', 'number', 'json', 'select', 'textarea', 'bool_or_text']).toContain(field.type);
      }
    });
  }

  it('rule has fn, expr, condition fields', () => {
    const keys = NODE_FIELDS.rule.map((f) => f.key);
    expect(keys).toContain('fn');
    expect(keys).toContain('expr');
    expect(keys).toContain('condition');
  });

  it('llm has model, prompt, output_schema, temperature, max_tokens, structured_retries', () => {
    const keys = NODE_FIELDS.llm.map((f) => f.key);
    expect(keys).toContain('model');
    expect(keys).toContain('prompt');
    expect(keys).toContain('output_schema');
    expect(keys).toContain('temperature');
    expect(keys).toContain('max_tokens');
    expect(keys).toContain('structured_retries');
  });

  it('agent has preset, agent_ref, task, tools, output_schema', () => {
    const keys = NODE_FIELDS.agent.map((f) => f.key);
    expect(keys).toContain('preset');
    expect(keys).toContain('agent_ref');
    expect(keys).toContain('task');
    expect(keys).toContain('tools');
    expect(keys).toContain('output_schema');
  });

  it('gate has checks, on_fail, max_retries, fallback', () => {
    const keys = NODE_FIELDS.gate.map((f) => f.key);
    expect(keys).toContain('checks');
    expect(keys).toContain('on_fail');
    expect(keys).toContain('max_retries');
    expect(keys).toContain('fallback');
  });

  it('human has prompt, form, assignee, expires_s, show', () => {
    const keys = NODE_FIELDS.human.map((f) => f.key);
    expect(keys).toContain('prompt');
    expect(keys).toContain('form');
    expect(keys).toContain('assignee');
    expect(keys).toContain('expires_s');
    expect(keys).toContain('show');
  });

  it('parallel has join, quorum', () => {
    const keys = NODE_FIELDS.parallel.map((f) => f.key);
    expect(keys).toContain('join');
    expect(keys).toContain('quorum');
  });

  it('loop has body, max_rounds, until, carry', () => {
    const keys = NODE_FIELDS.loop.map((f) => f.key);
    expect(keys).toContain('body');
    expect(keys).toContain('max_rounds');
    expect(keys).toContain('until');
    expect(keys).toContain('carry');
  });

  it('branch has no dedicated config fields (uses generic)', () => {
    // branch has no independent Config in backend — keep generic fields
    const fields = NODE_FIELDS.branch;
    expect(fields).toBeDefined();
    expect(fields.length).toBe(0);
  });
});

describe('configToForm', () => {
  it('converts rule config to form values', () => {
    const config = { fn: 'my_func', expr: 'x > 0' };
    const form = configToForm('rule', config);
    expect(form.fn).toBe('my_func');
    expect(form.expr).toBe('x > 0');
  });

  it('converts llm config with nested objects to flat form', () => {
    const config = {
      model: { name: 'gpt-4' },
      prompt: { user: 'hello' },
      temperature: 0.7,
      max_tokens: 100,
      structured_retries: 3,
    };
    const form = configToForm('llm', config);
    expect(form.model).toEqual({ name: 'gpt-4' });
    expect(form.prompt).toEqual({ user: 'hello' });
    expect(form.temperature).toBe(0.7);
    expect(form.max_tokens).toBe(100);
    expect(form.structured_retries).toBe(3);
  });

  it('returns empty strings for missing fields', () => {
    const form = configToForm('rule', {});
    expect(form.fn).toBe('');
    expect(form.expr).toBe('');
    expect(form.condition).toBe('');
  });

  it('preserves unknown keys in _unknown', () => {
    const config = { fn: 'test', custom_field: 'value', another: 42 };
    const form = configToForm('rule', config);
    expect(form.fn).toBe('test');
    expect(form._unknown).toEqual({ custom_field: 'value', another: 42 });
  });

  it('handles null/undefined config gracefully', () => {
    const form = configToForm('rule', null as never);
    expect(form.fn).toBe('');
    expect(form._unknown).toEqual({});
  });
});

describe('formToConfig', () => {
  it('converts rule form back to config', () => {
    const form = { fn: 'my_func', expr: 'x > 0', condition: '', _unknown: {} };
    const config = formToConfig('rule', form);
    expect(config).toEqual({ fn: 'my_func', expr: 'x > 0' });
  });

  it('omits empty string fields from config', () => {
    const form = { fn: 'test', expr: '', condition: '', _unknown: {} };
    const config = formToConfig('rule', form);
    expect(config).toEqual({ fn: 'test' });
    expect(config).not.toHaveProperty('expr');
    expect(config).not.toHaveProperty('condition');
  });

  it('restores unknown keys into config', () => {
    const form = { fn: 'test', _unknown: { custom: 'value', extra: 123 } };
    const config = formToConfig('rule', form);
    expect(config).toEqual({ fn: 'test', custom: 'value', extra: 123 });
  });

  it('round-trips llm config preserving structure', () => {
    const original = {
      model: { name: 'gpt-4', provider: 'openai' },
      prompt: { system: 'sys', user: 'usr' },
      output_schema: { type: 'object' },
      temperature: 0.5,
      max_tokens: 200,
      structured_retries: 2,
    };
    const form = configToForm('llm', original);
    const result = formToConfig('llm', form);
    expect(result).toEqual(original);
  });

  it('round-trips agent config', () => {
    const original = {
      preset: 'coder',
      task: { $const: 'do something' },
      tools: ['read', 'write'],
      output_schema: { type: 'object' },
    };
    const form = configToForm('agent', original);
    const result = formToConfig('agent', form);
    expect(result).toEqual(original);
  });

  it('round-trips gate config', () => {
    const original = {
      checks: [{ kind: 'expr', expr: 'x > 0' }],
      on_fail: 'fallback',
      max_retries: 3,
      fallback: { default: true },
    };
    const form = configToForm('gate', original);
    const result = formToConfig('gate', form);
    expect(result).toEqual(original);
  });

  it('round-trips human config', () => {
    const original = {
      prompt: 'approve?',
      form: { field: 'name' },
      assignee: 'alice',
      expires_s: 3600,
      show: ['summary'],
    };
    const form = configToForm('human', original);
    const result = formToConfig('human', form);
    expect(result).toEqual(original);
  });

  it('round-trips parallel config', () => {
    const original = { join: 'quorum', quorum: 2 };
    const form = configToForm('parallel', original);
    const result = formToConfig('parallel', form);
    expect(result).toEqual(original);
  });

  it('round-trips loop config', () => {
    const original = {
      body: { ref: 'sub' },
      max_rounds: 5,
      until: 'done',
      carry: ['result'],
    };
    const form = configToForm('loop', original);
    const result = formToConfig('loop', form);
    expect(result).toEqual(original);
  });
});

describe('parseConfigEdit', () => {
  it('parses valid JSON and returns form values', () => {
    const result = parseConfigEdit('rule', '{"fn":"test","expr":"x"}');
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.form.fn).toBe('test');
      expect(result.form.expr).toBe('x');
    }
  });

  it('preserves unknown keys when parsing JSON', () => {
    const result = parseConfigEdit('rule', '{"fn":"a","custom":"val"}');
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.form._unknown).toEqual({ custom: 'val' });
    }
  });

  it('returns error for invalid JSON', () => {
    const result = parseConfigEdit('rule', '{invalid json}');
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error).toBeTruthy();
    }
  });

  it('returns error for non-object JSON', () => {
    const result = parseConfigEdit('rule', '"just a string"');
    expect(result.ok).toBe(false);
  });

  it('returns error for array JSON', () => {
    const result = parseConfigEdit('rule', '[1,2,3]');
    expect(result.ok).toBe(false);
  });

  it('does not overwrite existing form on invalid JSON', () => {
    const existingForm = { fn: 'original', expr: '', condition: '', _unknown: {} };
    const result = parseConfigEdit('rule', '{bad}', existingForm);
    expect(result.ok).toBe(false);
    // The caller should keep the existing form when ok is false
  });

  it('handles empty object JSON', () => {
    const result = parseConfigEdit('rule', '{}');
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.form.fn).toBe('');
    }
  });

  it('round-trips through JSON text', () => {
    const original = { fn: 'test', expr: 'x > 0', custom: 'keep' };
    const form = configToForm('rule', original);
    const jsonText = JSON.stringify(formToConfig('rule', form));
    const parsed = parseConfigEdit('rule', jsonText);
    expect(parsed.ok).toBe(true);
    if (parsed.ok) {
      const finalConfig = formToConfig('rule', parsed.form);
      expect(finalConfig).toEqual(original);
    }
  });
});

// ---------------------------------------------------------------------------
// I2: bool field support — rule expr/condition can be boolean
// ---------------------------------------------------------------------------
describe('bool field round-trip (I2 fix)', () => {
  it('preserves boolean true for rule expr', () => {
    const config = { expr: true };
    const form = configToForm('rule', config);
    expect(form.expr).toBe(true);
    const result = formToConfig('rule', form);
    expect(result.expr).toBe(true);
  });

  it('preserves boolean false for rule condition', () => {
    const config = { condition: false };
    const form = configToForm('rule', config);
    expect(form.condition).toBe(false);
    const result = formToConfig('rule', form);
    expect(result.condition).toBe(false);
  });

  it('round-trips rule config with mixed bool and string values', () => {
    const original = { fn: 'check', expr: true, condition: false };
    const form = configToForm('rule', original);
    const result = formToConfig('rule', form);
    expect(result).toEqual(original);
  });

  it('round-trips rule config with bool expr through JSON text', () => {
    const original = { expr: true, condition: false };
    const form = configToForm('rule', original);
    const jsonText = JSON.stringify(formToConfig('rule', form));
    const parsed = parseConfigEdit('rule', jsonText);
    expect(parsed.ok).toBe(true);
    if (parsed.ok) {
      const finalConfig = formToConfig('rule', parsed.form);
      expect(finalConfig).toEqual(original);
    }
  });

  it('string "true" stays string, not coerced to bool', () => {
    const config = { expr: 'true' };
    const form = configToForm('rule', config);
    expect(form.expr).toBe('true');
    const result = formToConfig('rule', form);
    expect(result.expr).toBe('true');
  });
});

// ---------------------------------------------------------------------------
// I1: unknown key handling — deletion in JSON must not resurrect
// ---------------------------------------------------------------------------
describe('unknown key deletion via JSON (I1 fix)', () => {
  it('parseConfigEdit does not resurrect deleted unknown keys', () => {
    // User had config with custom key, then edits JSON to remove it
    const previousForm = configToForm('rule', { fn: 'test', custom: 'old' });
    expect(previousForm._unknown).toEqual({ custom: 'old' });

    // User edits JSON to remove "custom"
    const result = parseConfigEdit('rule', '{"fn":"test"}', previousForm);
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.form._unknown).toEqual({});
      const config = formToConfig('rule', result.form);
      expect(config).not.toHaveProperty('custom');
    }
  });

  it('parseConfigEdit uses only keys from parsed JSON, not previous form', () => {
    const previousForm = configToForm('rule', { fn: 'a', old_key: 'val' });
    const result = parseConfigEdit('rule', '{"fn":"b","new_key":"val2"}', previousForm);
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.form._unknown).toEqual({ new_key: 'val2' });
      expect(result.form._unknown).not.toHaveProperty('old_key');
    }
  });
});

// ---------------------------------------------------------------------------
// I1: type switch syncs form correctly
// ---------------------------------------------------------------------------
describe('syncFormForTypeChange (I1 fix)', () => {
  it('re-derives form from existing config when type changes', () => {
    const config = { model: { name: 'gpt-4' }, temperature: 0.7 };
    const oldForm = configToForm('rule', config);
    const newForm = syncFormForTypeChange('llm', config, oldForm);
    expect(newForm.model).toEqual({ name: 'gpt-4' });
    expect(newForm.temperature).toBe(0.7);
    // rule-specific fields should not appear
    expect(newForm.fn).toBeUndefined();
  });

  it('preserves unknown keys across type change', () => {
    const config = { fn: 'test', custom: 'keep' };
    const oldForm = configToForm('rule', config);
    const newForm = syncFormForTypeChange('llm', config, oldForm);
    expect(newForm._unknown).toEqual({ custom: 'keep', fn: 'test' });
  });

  it('produces same result as fresh configToForm', () => {
    const config = { checks: [{ kind: 'expr' }], on_fail: 'retry', extra: 42 };
    const fresh = configToForm('gate', config);
    const synced = syncFormForTypeChange('gate', config, { _unknown: {} });
    expect(synced).toEqual(fresh);
  });
});

// ---------------------------------------------------------------------------
// M1 re-review: string 'true'/'false' must not be coerced to boolean when the
// underlying config value is a string (only a boolean original may become bool).
// ---------------------------------------------------------------------------
describe('bool_or_text input edits (M1 re-review fix)', () => {
  it('keeps string "true" as a string when the original value was a string', () => {
    const form = configToForm('rule', { expr: 'true' });
    expect(form.expr).toBe('true');
    const next = applyFieldInput('rule', form, 'expr', 'true');
    expect(next.expr).toBe('true');
    expect(typeof next.expr).toBe('string');
    expect(formToConfig('rule', next)).toEqual({ expr: 'true' });
  });

  it('keeps string "false" as a string when the original value was a string', () => {
    const form = configToForm('rule', { condition: 'false' });
    const next = applyFieldInput('rule', form, 'condition', 'false');
    expect(next.condition).toBe('false');
    expect(formToConfig('rule', next)).toEqual({ condition: 'false' });
  });

  it('keeps string "true" typed into a previously empty field as a string', () => {
    const form = configToForm('rule', {});
    const next = applyFieldInput('rule', form, 'expr', 'true');
    expect(next.expr).toBe('true');
    expect(typeof next.expr).toBe('string');
  });

  it('preserves typed "true" over an existing boolean as boolean true', () => {
    const form = configToForm('rule', { expr: true });
    expect(form.expr).toBe(true);
    const next = applyFieldInput('rule', form, 'expr', 'true');
    expect(next.expr).toBe(true);
  });

  it('preserves typed "false" over an existing boolean as boolean false', () => {
    const form = configToForm('rule', { condition: false });
    const next = applyFieldInput('rule', form, 'condition', 'false');
    expect(next.condition).toBe(false);
  });

  it('a boolean original stays boolean after an unrelated edit round-trips', () => {
    const form = configToForm('rule', { fn: 'check', expr: true });
    const next = applyFieldInput('rule', form, 'fn', 'other');
    expect(next.expr).toBe(true);
    expect(formToConfig('rule', next)).toEqual({ fn: 'other', expr: true });
  });

  it('falls back to the raw string when editing a field that has no previous value', () => {
    const form = configToForm('rule', { fn: 'check' });
    const next = applyFieldInput('rule', form, 'expr', 'x > 0');
    expect(next.expr).toBe('x > 0');
    const boolish = applyFieldInput('rule', form, 'expr', 'true');
    expect(boolish.expr).toBe('true');
  });

  it('does not touch non-bool_or_text field values', () => {
    const form = configToForm('llm', { model: { name: 'gpt-4' } });
    const next = applyFieldInput('llm', form, 'temperature', '0.7');
    expect(next.temperature).toBe('0.7');
  });
});
