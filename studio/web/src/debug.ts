/**
 * Debug state management for journal cursor replay, single-step execution,
 * breakpoint pause/resume, and node inputs/outputs inspection.
 *
 * All state is derived from real journal activation events produced by the
 * backend Runner — no synthetic or incremented state.
 */
import type { JournalEvent } from './studio';

export type DebugState = {
  /** The full list of journal events from a run or replay. */
  readonly events: readonly JournalEvent[];
  /** Current cursor position (-1 = before first event). */
  cursor: number;
  /** Node IDs where breakpoints are set. */
  breakpoints: Set<string>;
  /** Whether execution is currently paused at a breakpoint. */
  paused: boolean;
  /** The node ID that caused the current pause (if any). */
  pausedAtNodeId: string | null;
};

/** Extract the node ID from a journal event. */
function eventNodeId(event: JournalEvent): string {
  return String(event.activation_id ?? event.node_id ?? event.nodeId ?? event.node ?? '');
}

/** Create an initial debug state from journal events. */
export function createDebugState(events: JournalEvent[]): DebugState {
  return {
    events,
    cursor: -1,
    breakpoints: new Set(),
    paused: false,
    pausedAtNodeId: null,
  };
}

/** Step forward one event. Pauses if landing on a breakpoint node. */
export function stepForward(state: DebugState): DebugState {
  if (state.cursor >= state.events.length - 1) return state;
  const nextCursor = state.cursor + 1;
  const event = state.events[nextCursor];
  const nodeId = eventNodeId(event);
  // Pause only if this node has a breakpoint AND we didn't just resume from it
  const shouldPause = Boolean(nodeId && state.breakpoints.has(nodeId) && state.pausedAtNodeId !== nodeId);
  return {
    ...state,
    cursor: nextCursor,
    paused: shouldPause,
    pausedAtNodeId: shouldPause ? nodeId : null,
  };
}

/** Step backward one event. Clears pause state. */
export function stepBackward(state: DebugState): DebugState {
  if (state.cursor <= -1) return state;
  return {
    ...state,
    cursor: state.cursor - 1,
    paused: false,
    pausedAtNodeId: null,
  };
}

/** Toggle a breakpoint on a node ID. */
export function toggleBreakpoint(state: DebugState, nodeId: string): DebugState {
  const next = new Set(state.breakpoints);
  if (next.has(nodeId)) {
    next.delete(nodeId);
  } else {
    next.add(nodeId);
  }
  return { ...state, breakpoints: next };
}

/** Get events up to and including the cursor position. */
export function cursorEvents(state: DebugState): JournalEvent[] {
  if (state.cursor < 0) return [];
  return state.events.slice(0, state.cursor + 1) as JournalEvent[];
}

/** Check if currently paused at a breakpoint. */
export function isPausedAtBreakpoint(state: DebugState): boolean {
  return state.paused && state.pausedAtNodeId !== null;
}

/** Resume execution from a breakpoint pause. */
export function resumeFromBreakpoint(state: DebugState): DebugState {
  if (!state.paused) return state;
  return {
    ...state,
    paused: false,
    // Keep pausedAtNodeId so stepForward won't re-pause on same node
  };
}

/** Extract outputs from the event at the current cursor. */
export function nodeOutputsAtCursor(state: DebugState): Record<string, unknown> {
  if (state.cursor < 0 || state.cursor >= state.events.length) return {};
  const event = state.events[state.cursor];
  return (event.outputs ?? {}) as Record<string, unknown>;
}

/** Extract inputs from the event at the current cursor. */
export function nodeInputsAtCursor(state: DebugState): Record<string, unknown> {
  if (state.cursor < 0 || state.cursor >= state.events.length) return {};
  const event = state.events[state.cursor];
  return (event.inputs ?? {}) as Record<string, unknown>;
}
