import { describe, expect, it, vi } from 'vitest';
import {
  journalRows,
  nodeStatuses,
  stepRun,
  resumeRun,
  startSteppedRun,
  type JournalEvent,
  type JournalRow,
  type RunResponse,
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
  createSteppedRunState,
  resetSteppedState,
  updateSteppedState,
  toggleSteppedBreakpoint,
  breakpointNodeId,
  activeDebugIO,
  type DebugState,
  type SteppedRunState,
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

describe('cursor derivation shows different data per node (M3 rework)', () => {
  // Events shaped like real backend output after M3 rework:
  // node_completed events carry resolved mapped inputs.
  const REAL_EVENTS: JournalEvent[] = [
    { seq: 0, kind: 'node_completed', activation_id: 'fetch', outputs: { text: 'hello' }, inputs: {} },
    { seq: 1, kind: 'node_completed', activation_id: 'transform', outputs: { result: 'HELLO' }, inputs: { raw: 'hello', mode: 'upper' } },
    { seq: 2, kind: 'node_completed', activation_id: 'publish', outputs: { url: '/out' }, inputs: { content: 'HELLO', target: 'web' } },
  ];

  it('shows different inputs at different cursor positions', () => {
    let state = createDebugState(REAL_EVENTS);
    // Cursor at fetch: no mapped inputs
    state = stepForward(state);
    expect(nodeInputsAtCursor(state)).toEqual({});

    // Cursor at transform: has mapped inputs from fetch output
    state = stepForward(state);
    expect(nodeInputsAtCursor(state)).toEqual({ raw: 'hello', mode: 'upper' });

    // Cursor at publish: different mapped inputs
    state = stepForward(state);
    expect(nodeInputsAtCursor(state)).toEqual({ content: 'HELLO', target: 'web' });
  });

  it('shows different outputs at different cursor positions', () => {
    let state = createDebugState(REAL_EVENTS);
    state = stepForward(state);
    expect(nodeOutputsAtCursor(state)).toEqual({ text: 'hello' });

    state = stepForward(state);
    expect(nodeOutputsAtCursor(state)).toEqual({ result: 'HELLO' });

    state = stepForward(state);
    expect(nodeOutputsAtCursor(state)).toEqual({ url: '/out' });
  });

  it('stepping backward restores previous node data', () => {
    let state = createDebugState(REAL_EVENTS);
    // Advance to transform
    state = stepForward(state); // fetch
    state = stepForward(state); // transform
    expect(nodeInputsAtCursor(state)).toEqual({ raw: 'hello', mode: 'upper' });
    expect(nodeOutputsAtCursor(state)).toEqual({ result: 'HELLO' });

    // Step back to fetch
    state = stepBackward(state);
    expect(nodeInputsAtCursor(state)).toEqual({});
    expect(nodeOutputsAtCursor(state)).toEqual({ text: 'hello' });
  });

  it('handles backward-compatible events without inputs field', () => {
    // Old journal events may lack the inputs key; cursor should still work
    const legacyEvents: JournalEvent[] = [
      { seq: 0, kind: 'node_completed', activation_id: 'old-node', outputs: { ok: true } },
    ];
    const state = { ...createDebugState(legacyEvents), cursor: 0 };
    expect(nodeOutputsAtCursor(state)).toEqual({ ok: true });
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

// --- Real API-backed stepping state ---

describe('stepped run state', () => {
  it('creates initial stepped state', () => {
    const state = createSteppedRunState();
    expect(state.runId).toBe('');
    expect(state.isPaused).toBe(false);
    expect(state.status).toBe('idle');
    expect(state.breakpoints).toEqual(new Set());
  });

  it('updates state from stepped response', () => {
    const response: RunResponse = {
      id: 'run-1', status: 'stepped',
      events: [{ seq: 0, kind: 'node_completed', activation_id: 'a', outputs: { ok: true } }],
      stop_reason: 'step_limit:1',
    };
    const state = updateSteppedState(createSteppedRunState(), response);
    expect(state.runId).toBe('run-1');
    expect(state.isPaused).toBe(true);
    expect(state.status).toBe('stepped');
    expect(state.lastResponse).toBe(response);
  });

  it('updates state from breakpoint response', () => {
    const response: RunResponse = {
      id: 'run-2', status: 'breakpoint',
      events: [
        { seq: 0, kind: 'node_completed', activation_id: 'a', outputs: {} },
        { seq: 1, kind: 'breakpoint_hit', node_id: 'b' },
      ],
      stop_reason: 'breakpoint:b',
    };
    const state = updateSteppedState(createSteppedRunState(), response);
    expect(state.isPaused).toBe(true);
    expect(state.status).toBe('breakpoint');
  });

  it('marks completed response as not paused', () => {
    const response: RunResponse = { id: 'run-3', status: 'completed', events: [], stop_reason: null };
    const prev = { ...createSteppedRunState(), isPaused: true, status: 'stepped' };
    const state = updateSteppedState(prev, response);
    expect(state.isPaused).toBe(false);
    expect(state.status).toBe('completed');
  });

  it('toggles breakpoints on stepped state', () => {
    let state = createSteppedRunState();
    state = toggleSteppedBreakpoint(state, 'node-x');
    expect(state.breakpoints.has('node-x')).toBe(true);
    state = toggleSteppedBreakpoint(state, 'node-x');
    expect(state.breakpoints.has('node-x')).toBe(false);
  });
});

describe('breakpoint node ID extraction', () => {
  it('extracts node ID from breakpoint stop_reason', () => {
    const response: RunResponse = { id: 'r', status: 'breakpoint', stop_reason: 'breakpoint:my-node', events: [] };
    expect(breakpointNodeId(response)).toBe('my-node');
  });

  it('falls back to breakpoint_hit event', () => {
    const response: RunResponse = {
      id: 'r', status: 'breakpoint', stop_reason: null,
      events: [{ seq: 0, kind: 'breakpoint_hit', node_id: 'fallback-node' }],
    };
    expect(breakpointNodeId(response)).toBe('fallback-node');
  });

  it('returns null for non-breakpoint responses', () => {
    const response: RunResponse = { id: 'r', status: 'stepped', stop_reason: 'step_limit:1', events: [] };
    expect(breakpointNodeId(response)).toBeNull();
  });
});

describe('step/resume API functions', () => {
  it('stepRun calls POST /api/runs/{id}/step', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 'r1', status: 'stepped', events: [] }), { status: 200 }));
    await stepRun('r1', fetcher);
    expect(fetcher).toHaveBeenCalledWith('/api/runs/r1/step', expect.objectContaining({ method: 'POST' }));
  });

  it('resumeRun calls POST /api/runs/{id}/resume', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 'r1', status: 'completed', events: [] }), { status: 200 }));
    await resumeRun('r1', fetcher);
    expect(fetcher).toHaveBeenCalledWith('/api/runs/r1/resume', expect.objectContaining({ method: 'POST' }));
  });

  it('startSteppedRun sends stepped:true and breakpoints', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 'r1', status: 'stepped', events: [] }), { status: 200 }));
    await startSteppedRun('spec-1', {}, ['node-b'], fetcher);
    expect(fetcher).toHaveBeenCalledWith('/api/specs/spec-1/runs', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ inputs: {}, stepped: true, breakpoints: ['node-b'] }),
    }));
  });
});

describe('breakpoint_hit event maps to paused status', () => {
  it('maps breakpoint_hit kind to paused in journalRows', () => {
    const rows = journalRows({ events: [
      { seq: 0, kind: 'breakpoint_hit', node_id: 'check' },
    ] });
    expect(rows[0].status).toBe('paused');
    expect(nodeStatuses(rows)).toEqual({ check: 'paused' });
  });
});

describe('breakpoint persistence semantics', () => {
  it('breakpoints persist across step calls within a stepped run', () => {
    // Breakpoints set at run start are stored server-side and reused by
    // /step and /resume endpoints. They remain active for the run lifetime.
    let state = createSteppedRunState();
    state = toggleSteppedBreakpoint(state, 'node-x');
    expect(state.breakpoints.has('node-x')).toBe(true);
    // The breakpoint set is passed as the `breakpoints` param to startSteppedRun.
    expect(Array.from(state.breakpoints)).toEqual(['node-x']);
  });

  it('resetSteppedState preserves breakpoints and clears run state', () => {
    // resetSteppedState is the pure function used by App.tsx on full run.
    let state = createSteppedRunState();
    state = toggleSteppedBreakpoint(state, 'keep-me');
    state = updateSteppedState(state, { id: 'old-run', status: 'stepped', events: [], stop_reason: 'step_limit:1' });
    expect(state.runId).toBe('old-run');
    expect(state.isPaused).toBe(true);
    const reset = resetSteppedState(state);
    expect(reset.breakpoints.has('keep-me')).toBe(true);
    expect(reset.runId).toBe('');
    expect(reset.isPaused).toBe(false);
    expect(reset.status).toBe('idle');
    expect(reset.lastResponse).toBeNull();
  });
});

// --- activeDebugIO: unified I/O selection for cursor and stepped modes ---

describe('activeDebugIO', () => {
  const CURSOR_EVENTS: JournalEvent[] = [
    { seq: 0, kind: 'node_completed', activation_id: 'fetch', outputs: { text: 'hello' }, inputs: {} },
    { seq: 1, kind: 'node_completed', activation_id: 'transform', outputs: { result: 'HELLO' }, inputs: { raw: 'hello' } },
    { seq: 2, kind: 'node_completed', activation_id: 'publish', outputs: { url: '/out' }, inputs: { content: 'HELLO' } },
  ];

  describe('cursor mode (no stepped run)', () => {
    it('returns empty when cursor is -1', () => {
      const debug = createDebugState(CURSOR_EVENTS);
      const stepped = createSteppedRunState();
      const io = activeDebugIO(debug, stepped);
      expect(io.nodeId).toBe('');
      expect(io.inputs).toEqual({});
      expect(io.outputs).toEqual({});
    });

    it('returns inputs/outputs from nodeInputsAtCursor/nodeOutputsAtCursor', () => {
      let debug = createDebugState(CURSOR_EVENTS);
      const stepped = createSteppedRunState();
      // Step to transform (seq 1)
      debug = stepForward(debug); // fetch
      debug = stepForward(debug); // transform
      const io = activeDebugIO(debug, stepped);
      expect(io.nodeId).toBe('transform');
      expect(io.inputs).toEqual({ raw: 'hello' });
      expect(io.outputs).toEqual({ result: 'HELLO' });
    });

    it('shows different data at different cursors', () => {
      let debug = createDebugState(CURSOR_EVENTS);
      const stepped = createSteppedRunState();
      debug = stepForward(debug); // fetch
      const io1 = activeDebugIO(debug, stepped);
      expect(io1.nodeId).toBe('fetch');
      expect(io1.outputs).toEqual({ text: 'hello' });

      debug = stepForward(debug); // transform
      const io2 = activeDebugIO(debug, stepped);
      expect(io2.nodeId).toBe('transform');
      expect(io2.inputs).toEqual({ raw: 'hello' });
    });
  });

  describe('stepped mode (active stepped run)', () => {
    it('uses last completed event from stepped.lastResponse', () => {
      const debug = createDebugState([]);
      const stepped = updateSteppedState(createSteppedRunState(), {
        id: 'run-1', status: 'stepped',
        events: [
          { seq: 0, kind: 'node_completed', activation_id: 'a', outputs: { ok: true }, inputs: { x: 1 } },
        ],
        stop_reason: 'step_limit:1',
      });
      const io = activeDebugIO(debug, stepped);
      expect(io.nodeId).toBe('a');
      expect(io.inputs).toEqual({ x: 1 });
      expect(io.outputs).toEqual({ ok: true });
    });

    it('prefers stepped response over cursor state when both exist', () => {
      let debug = createDebugState(CURSOR_EVENTS);
      debug = stepForward(debug); // fetch
      const stepped = updateSteppedState(createSteppedRunState(), {
        id: 'run-2', status: 'stepped',
        events: [
          { seq: 0, kind: 'node_completed', activation_id: 'stepper-node', outputs: { stepped: true }, inputs: { from: 'api' } },
        ],
        stop_reason: 'step_limit:1',
      });
      const io = activeDebugIO(debug, stepped);
      // Should use stepped response, NOT cursor position
      expect(io.nodeId).toBe('stepper-node');
      expect(io.inputs).toEqual({ from: 'api' });
    });

    it('returns empty when stepped response has no completed events', () => {
      const debug = createDebugState([]);
      const stepped = updateSteppedState(createSteppedRunState(), {
        id: 'run-3', status: 'breakpoint',
        events: [{ seq: 0, kind: 'breakpoint_hit', node_id: 'bp-node' }],
        stop_reason: 'breakpoint:bp-node',
      });
      const io = activeDebugIO(debug, stepped);
      expect(io.nodeId).toBe('');
      expect(io.inputs).toEqual({});
      expect(io.outputs).toEqual({});
    });
  });
});
