/**
 * Debug state management for journal cursor replay, single-step execution,
 * breakpoint pause/resume, and node inputs/outputs inspection.
 *
 * Two modes:
 * 1. Cursor replay: local cursor over completed events for viewing history.
 * 2. Real stepping: calls backend step/resume/breakpoint APIs that drive
 *    the Runner with stop_after/stop_nodes, returning real paused states.
 */
import { journalRows, type JournalEvent, type JournalRow, type RunResponse } from './studio';

// --- Cursor replay (unchanged, for journal viewing) ---

export type DebugState = {
  readonly events: readonly JournalEvent[];
  cursor: number;
  breakpoints: Set<string>;
  paused: boolean;
  pausedAtNodeId: string | null;
};

function eventNodeId(event: JournalEvent): string {
  return String(event.activation_id ?? event.node_id ?? event.nodeId ?? event.node ?? '');
}

export function createDebugState(events: JournalEvent[]): DebugState {
  return { events, cursor: -1, breakpoints: new Set(), paused: false, pausedAtNodeId: null };
}

export function stepForward(state: DebugState): DebugState {
  if (state.cursor >= state.events.length - 1) return state;
  const nextCursor = state.cursor + 1;
  const event = state.events[nextCursor];
  const nodeId = eventNodeId(event);
  const shouldPause = Boolean(nodeId && state.breakpoints.has(nodeId) && state.pausedAtNodeId !== nodeId);
  return { ...state, cursor: nextCursor, paused: shouldPause, pausedAtNodeId: shouldPause ? nodeId : null };
}

export function stepBackward(state: DebugState): DebugState {
  if (state.cursor <= -1) return state;
  return { ...state, cursor: state.cursor - 1, paused: false, pausedAtNodeId: null };
}

export function toggleBreakpoint(state: DebugState, nodeId: string): DebugState {
  const next = new Set(state.breakpoints);
  if (next.has(nodeId)) next.delete(nodeId); else next.add(nodeId);
  return { ...state, breakpoints: next };
}

export function cursorEvents(state: DebugState): JournalEvent[] {
  if (state.cursor < 0) return [];
  return state.events.slice(0, state.cursor + 1) as JournalEvent[];
}

export function isPausedAtBreakpoint(state: DebugState): boolean {
  return state.paused && state.pausedAtNodeId !== null;
}

export function resumeFromBreakpoint(state: DebugState): DebugState {
  if (!state.paused) return state;
  return { ...state, paused: false };
}

export function nodeOutputsAtCursor(state: DebugState): Record<string, unknown> {
  if (state.cursor < 0 || state.cursor >= state.events.length) return {};
  return (state.events[state.cursor].outputs ?? {}) as Record<string, unknown>;
}

export function nodeInputsAtCursor(state: DebugState): Record<string, unknown> {
  if (state.cursor < 0 || state.cursor >= state.events.length) return {};
  return (state.events[state.cursor].inputs ?? {}) as Record<string, unknown>;
}

// --- Real API-backed stepping state ---

export type SteppedRunState = {
  /** Current run ID being stepped through. */
  runId: string;
  /** Latest run response from the backend. */
  lastResponse: RunResponse | null;
  /** Whether the run is currently paused (stepped or breakpoint). */
  isPaused: boolean;
  /** The status from the last backend response. */
  status: string;
  /** Node IDs where breakpoints are set for the next run/resume. */
  breakpoints: Set<string>;
};

export function createSteppedRunState(): SteppedRunState {
  return { runId: '', lastResponse: null, isPaused: false, status: 'idle', breakpoints: new Set() };
}

/** Reset stepped state for a new full run, preserving user-set breakpoints. */
export function resetSteppedState(prev: SteppedRunState): SteppedRunState {
  return { ...createSteppedRunState(), breakpoints: prev.breakpoints };
}

export function updateSteppedState(prev: SteppedRunState, response: RunResponse): SteppedRunState {
  const isPaused = response.status === 'stepped' || response.status === 'breakpoint';
  return {
    ...prev,
    runId: response.id,
    lastResponse: response,
    isPaused,
    status: response.status,
  };
}

export function toggleSteppedBreakpoint(state: SteppedRunState, nodeId: string): SteppedRunState {
  const next = new Set(state.breakpoints);
  if (next.has(nodeId)) next.delete(nodeId); else next.add(nodeId);
  return { ...state, breakpoints: next };
}

/** Unified I/O selection for cursor replay and stepped modes.
 *  When debug.cursor >= 0, always derives I/O from the cursor position
 *  (this enables range-slider replay even during stepped terminal states).
 *  Only when cursor is -1 does it fall back to stepped.lastResponse latest.
 */
export type ActiveDebugIO = {
  nodeId: string;
  inputs: Record<string, unknown>;
  outputs: Record<string, unknown>;
};

export function activeDebugIO(debug: DebugState, stepped: SteppedRunState): ActiveDebugIO {
  // When cursor is positioned (>= 0), always use cursor-based I/O.
  // This applies in both pure replay mode AND stepped terminal/paused states,
  // enabling the range slider to replay I/O at any event position.
  if (debug.cursor >= 0 && debug.cursor < debug.events.length) {
    const event = debug.events[debug.cursor];
    const nodeId = eventNodeId(event);
    return {
      nodeId,
      inputs: nodeInputsAtCursor(debug),
      outputs: nodeOutputsAtCursor(debug),
    };
  }
  // Cursor at -1: fall back to stepped latest if available
  if (stepped.runId && stepped.lastResponse) {
    const events = stepped.lastResponse.events ?? [];
    const lastCompleted = events.filter((e) => e.kind === 'node_completed').pop();
    if (!lastCompleted) return { nodeId: '', inputs: {}, outputs: {} };
    return {
      nodeId: String(lastCompleted.activation_id ?? lastCompleted.node_id ?? ''),
      inputs: (lastCompleted.inputs ?? {}) as Record<string, unknown>,
      outputs: (lastCompleted.outputs ?? {}) as Record<string, unknown>,
    };
  }
  return { nodeId: '', inputs: {}, outputs: {} };
}

/** Set cursor to an absolute position (for range slider binding).
 *  Clamps to valid range [0, events.length-1]. Clears paused state since
 *  range dragging is a view-only operation. */
export function setCursor(state: DebugState, position: number): DebugState {
  if (state.events.length === 0) return state;
  const clamped = Math.max(0, Math.min(position, state.events.length - 1));
  if (clamped === state.cursor && !state.paused) return state;
  return { ...state, cursor: clamped, paused: false, pausedAtNodeId: null };
}

/** Result of applying a cursor change: updated debug state + scoped journal rows.
 *  Used by applyCursorView so that range/prev/next all share one code path
 *  that updates both debug state and the visible journal list. */
export type CursorViewResult = {
  debug: DebugState;
  rows: JournalRow[];
};

/** Unified cursor application: moves cursor, computes scoped events,
 *  and returns journal rows for the truncated view. All cursor-moving
 *  UI actions (range onChange, Prev, Next) should use this. */
export function applyCursorView(
  _prev: DebugState,
  nextDebug: DebugState,
): CursorViewResult {
  const scoped = cursorEvents(nextDebug);
  return { debug: nextDebug, rows: journalRows({ events: scoped }) };
}

/** Determine whether cursor replay controls should be visible.
 *  Shows when there are events to browse AND either no stepped run is active,
 *  or the stepped run has reached a terminal/paused state (completed, failed,
 *  stepped, breakpoint). Hides during active running with no events. */
export function shouldShowCursorControls(debug: DebugState, stepped: SteppedRunState): boolean {
  if (debug.events.length === 0) return false;
  // No stepped run → classic cursor replay mode
  if (!stepped.runId) return true;
  // Stepped run active: show cursor controls when paused or terminal
  const terminalOrPaused = ['completed', 'failed', 'stepped', 'breakpoint', 'cancelled'];
  return terminalOrPaused.includes(stepped.status);
}

/** Reset cursor to the latest event (last index). Used after Resume/Step
 *  to snap the view back to the most recent state. */
export function cursorToLatest(state: DebugState): DebugState {
  if (state.events.length === 0) return state;
  const latest = state.events.length - 1;
  if (state.cursor === latest && !state.paused) return state;
  return { ...state, cursor: latest, paused: false, pausedAtNodeId: null };
}

/** Extract the node ID that caused a breakpoint pause from the response. */
export function breakpointNodeId(response: RunResponse): string | null {
  if (response.status !== 'breakpoint') return null;
  const reason = response.stop_reason ?? '';
  if (typeof reason === 'string' && reason.startsWith('breakpoint:')) {
    return reason.slice('breakpoint:'.length);
  }
  // Fallback: find breakpoint_hit event
  const bpEvent = (response.events ?? []).find((e) => e.kind === 'breakpoint_hit');
  return bpEvent ? String(bpEvent.node_id ?? bpEvent.activation_id ?? '') : null;
}
