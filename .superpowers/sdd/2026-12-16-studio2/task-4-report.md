# Task 4 Report: M4 Canvas Experience

## Summary

Implemented deterministic topological layout, explicit fit view, MiniMap status colors, and undo/redo for the LOOM Studio canvas. All work follows strict TDD with pure-function modules.

## Files Created

- **`studio/web/src/layout.ts`** — Pure-function deterministic topological layout using Kahn's algorithm with cycle-breaking fallback. Produces stable positions across repeated calls; handles disconnected nodes and preserves existing layout positions.
- **`studio/web/src/history.ts`** — Pure-function undo/redo history reducer supporting addNode, removeNode, addEdge, removeEdge, and moveNode actions. New actions clear the redo stack.
- **`studio/web/tests/layout.test.ts`** — 6 tests covering determinism, distinct positions, cycle handling, disconnected nodes, existing layout preservation, and stability.
- **`studio/web/tests/history.test.ts`** — 11 tests covering empty state, push/undo/redo for all action types, redo clearing on new actions, no-op on empty stacks, and sequential multi-action correctness.

## Files Modified

- **`studio/web/src/App.tsx`**:
  - Wrapped in `ReactFlowProvider` for `useReactFlow()` access
  - Added `miniMapNodeColor()` function mapping run status → color
  - Integrated `history` state with `recordAction`, `handleUndo`, `handleRedo`
  - Keyboard shortcuts: Cmd/Ctrl+Z (undo), Shift+Cmd/Ctrl+Z or Ctrl+Y (redo) — skipped when focus is in input/textarea/select
  - `addNode` records `addNode` action in history
  - `onConnect` records `addEdge` action in history
  - Added `autoLayout()` using `computeLayout` + `fitView`
  - Canvas toolbar: Layout, Fit, Undo, Redo buttons
  - `<MiniMap nodeColor={miniMapNodeColor} maskColor="rgba(0,0,0,0.08)" />`

- **`studio/web/src/style.css`**:
  - Added `.canvas-actions` overlay styling for toolbar buttons

## Test Results

```
 ✓ tests/converter.test.ts (2 tests)
 ✓ tests/layout.test.ts (6 tests)
 ✓ tests/history.test.ts (11 tests)
 ✓ tests/studio.test.ts (8 tests)
 ✓ tests/nodeConfig.test.ts (56 tests)
 ✓ tests/debug.test.ts (32 tests)
 ✓ tests/templates.test.ts (37 tests)

 Test Files  7 passed (7)
      Tests  152 passed (152)
```

## Build

Vite production build succeeds: 65 modules transformed, output ~367 KB JS + ~22 KB CSS.

## Design Decisions

1. **Pure functions first**: `layout.ts` and `history.ts` have zero React dependencies, making them trivially testable without DOM or component rendering.
2. **Cycle handling**: Kahn's algorithm breaks cycles by selecting the lexicographically first remaining node when no zero-in-degree nodes exist. This guarantees determinism.
3. **History granularity**: Each user action (add node, connect edge) is recorded as a discrete reversible action. The React integration calls `recordAction` at the point of actual state change, not in a separate reducer, ensuring UI changes are always tracked.
4. **Keyboard shortcut guard**: Undo/redo shortcuts are suppressed when focus is in form inputs to avoid interfering with text editing.
5. **MiniMap colors**: Direct mapping from `NodeRunStatus` to hex colors matching the existing node border/status palette in style.css.
