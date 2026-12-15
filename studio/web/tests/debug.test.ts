import { describe, expect, it } from 'vitest';
import {
  journalRows,
  nodeStatuses,
  type JournalEvent,
  type JournalRow,
} from '../src/studio';
import {
  createDebugState,
  stepForward,
  stepBackward,
  toggleBreakpoint,
  cursorEvents,
  nodeInputsAtCursor,
  nodeOutputsAtCursor,
  isPausedAtBreakpoint,
  resumeFromBreakpoint,
  type DebugState,
} from '../src/debug';

// Real-shaped journal events matching backend activation event schema.
const SAMPLE_EVENTS: JournalEvent[] = [
  { seq: 0, kind: 'node_completed', activation_id: 'start', outputs: { value: true }, inputs: {} },
  { seq: 1, kind: 'pending_writes', activation_id: 'transform', writes: { x: 42 }, output: { x: 42 }, inputs: { raw: 'data' } },
  { seq: 2, kind: 'node_completed', activation_id: 'transform', outputs: { x: 42 }, inputs: { raw: 'data' } },
  { seq: 3, kind: 'human_pending', activation_id: 'review', prompt: 'Approve this report', inputs: { draft: 'v1' } },
  { seq: 4, kind: 'node_completed', activation_id: 'finish', outputs: { done: true }, inputs: { approved: true } },
];

describe('debug state creation', () => {
  it('creates a debug state with cursor at -1 (before first event)', () => {
    const state = createDebugState(SAMPLE_EVENTS);
    expect(state.cursor).toBe(-1);
    expect(state.events).toBe(SAMPLE_EVENTS);
    expect(state.breakpoints).toEqual(new Set());
    expect(state.paused).toBe(false);
  });

  it('creates a debug state from empty events', () => {
    const state = createDebugState([]);
    expect(state.cursor).toBe(-1);
    expect(state.events).toEqual([]);
  });
});

describe('single-step execution', () => {
  it('steps forward one event at a time', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = stepForward(state);
    expect(state.cursor).toBe(0);
    state = stepForward(state);
    expect(state.cursor).toBe(1);
    state = stepForward(state);
    expect(state.cursor).toBe(2);
  });

  it('does not step past the last event', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    for (let i = 0; i < SAMPLE_EVENTS.length + 5; i++) {
      state = stepForward(state);
    }
    expect(state.cursor).toBe(SAMPLE_EVENTS.length - 1);
  });

  it('steps backward one event at a time', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = stepForward(state);
    state = stepForward(state);
    expect(state.cursor).toBe(1);
    state = stepBackward(state);
    expect(state.cursor).toBe(0);
  });

  it('does not step backward past -1', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = stepBackward(state);
    expect(state.cursor).toBe(-1);
  });
});

describe('breakpoint pause and resume', () => {
  it('toggles breakpoints on node ids', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = toggleBreakpoint(state, 'transform');
    expect(state.breakpoints.has('transform')).toBe(true);
    state = toggleBreakpoint(state, 'transform');
    expect(state.breakpoints.has('transform')).toBe(false);
  });

  it('pauses when stepping onto a breakpoint node', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = toggleBreakpoint(state, 'transform');
    state = stepForward(state); // seq 0: start — no breakpoint
    expect(state.paused).toBe(false);
    state = stepForward(state); // seq 1: transform — breakpoint!
    expect(state.paused).toBe(true);
    expect(isPausedAtBreakpoint(state)).toBe(true);
  });

  it('resumes from breakpoint and continues stepping', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = toggleBreakpoint(state, 'transform');
    state = stepForward(state); // seq 0
    state = stepForward(state); // seq 1 — paused
    expect(state.paused).toBe(true);
    state = resumeFromBreakpoint(state);
    expect(state.paused).toBe(false);
    state = stepForward(state); // seq 2
    expect(state.cursor).toBe(2);
    expect(state.paused).toBe(false);
  });

  it('does not re-pause on the same breakpoint without leaving', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    state = toggleBreakpoint(state, 'transform');
    state = stepForward(state); // seq 0
    state = stepForward(state); // seq 1 — paused
    state = resumeFromBreakpoint(state);
    // Stepping to seq 2 (also transform) should NOT re-pause
    // because we just resumed from this breakpoint
    state = stepForward(state); // seq 2
    expect(state.paused).toBe(false);
    expect(state.cursor).toBe(2);
  });
});

describe('cursor-scoped events', () => {
  it('returns events up to and including the cursor position', () => {
    const state = { ...createDebugState(SAMPLE_EVENTS), cursor: 2 };
    const scoped = cursorEvents(state);
    expect(scoped).toHaveLength(3);
    expect(scoped[0].seq).toBe(0);
    expect(scoped[2].seq).toBe(2);
  });

  it('returns empty array when cursor is -1', () => {
    const state = createDebugState(SAMPLE_EVENTS);
    expect(cursorEvents(state)).toEqual([]);
  });

  it('returns all events when cursor is at the end', () => {
    const state = { ...createDebugState(SAMPLE_EVENTS), cursor: SAMPLE_EVENTS.length - 1 };
    expect(cursorEvents(state)).toHaveLength(SAMPLE_EVENTS.length);
  });
});

describe('node inputs and outputs at cursor', () => {
  it('extracts outputs from the event at cursor', () => {
    const state = { ...createDebugState(SAMPLE_EVENTS), cursor: 0 };
    const outputs = nodeOutputsAtCursor(state);
    expect(outputs).toEqual({ value: true });
  });

  it('extracts inputs from the event at cursor', () => {
    const state = { ...createDebugState(SAMPLE_EVENTS), cursor: 2 };
    const inputs = nodeInputsAtCursor(state);
    expect(inputs).toEqual({ raw: 'data' });
  });

  it('returns empty object when cursor is -1', () => {
    const state = createDebugState(SAMPLE_EVENTS);
    expect(nodeOutputsAtCursor(state)).toEqual({});
    expect(nodeInputsAtCursor(state)).toEqual({});
  });

  it('returns empty object when event has no inputs/outputs field', () => {
    const events: JournalEvent[] = [{ seq: 0, kind: 'node_retry', node_id: 'x', attempt: 1 }];
    const state = { ...createDebugState(events), cursor: 0 };
    expect(nodeOutputsAtCursor(state)).toEqual({});
    expect(nodeInputsAtCursor(state)).toEqual({});
  });
});

describe('debug state integrates with existing journalRows/nodeStatuses', () => {
  it('cursor-scoped events produce correct partial node statuses', () => {
    let state = createDebugState(SAMPLE_EVENTS);
    // Step to seq 0 only: start completed
    state = stepForward(state);
    const rows = journalRows({ events: cursorEvents(state) });
    const statuses = nodeStatuses(rows);
    expect(statuses).toEqual({ start: 'completed' });

    // Step to seq 2: start + transform completed
    state = stepForward(state);
    state = stepForward(state);
    const rows2 = journalRows({ events: cursorEvents(state) });
    const statuses2 = nodeStatuses(rows2);
    expect(statuses2.start).toBe('completed');
    expect(statuses2.transform).toBe('completed');
  });
});
