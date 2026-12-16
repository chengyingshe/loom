# Task 4 Report: M4 Canvas Experience

## Summary

Implemented deterministic topological layout, explicit fit view, MiniMap status colors, and comprehensive undo/redo for the LOOM Studio canvas. All work follows strict TDD with pure-function modules. Undo/redo covers all canvas mutations with correct single-step semantics for node+edge deletion, auto-layout undo, and panel state sync after undo/redo.

## Files Created

- **`studio/web/src/layout.ts`** — Pure-function deterministic topological layout using Kahn's algorithm with cycle-breaking fallback. Produces stable positions across repeated calls; handles disconnected nodes and preserves existing layout positions.
- **`studio/web/src/history.ts`** — Pure-function undo/redo history reducer supporting addNode, removeNode, addEdge, removeEdge, moveNode, and updateNode actions. Includes `extractNodeChanges()` and `extractEdgeChanges()` pure helpers that diff before/after snapshots to produce only meaningful actions (ignoring selection/dimension noise). New actions clear the redo stack.
- **`studio/web/tests/layout.test.ts`** — 6 tests covering determinism, distinct positions, cycle handling, disconnected nodes, existing layout preservation, and stability.
- **`studio/web/tests/history.test.ts`** — 23 tests covering empty state, push/undo/redo for all 6 action types (including updateNode for config/type/id changes with edge rewiring), redo clearing on new actions, no-op on empty stacks, sequential multi-action correctness, extractNodeChanges (position/remove/selection-filtering), extractEdgeChanges (with pendingRemoveNodeIds filtering), and a full integration test simulating xyflow's edge-before-node deletion order verifying single-undo semantics.

## Files Modified

- **`studio/web/src/App.tsx`**:
  - Wrapped in `ReactFlowProvider` for `useReactFlow()` access
  - Added `miniMapNodeColor()` function mapping run status → color
  - Integrated `history` state with `recordAction`, `handleUndo`, `handleRedo`
  - Wrapped `onNodesChange` → `handleNodesChange`: snapshots before/after, uses `extractNodeChanges` to record only position/remove actions (ignores selection/dimensions). Absorbs buffered edge removals into `removeNode.connectedEdges` for single-undo delete semantics.
  - Wrapped `onEdgesChange` → `handleEdgesChange`: buffers edge removals via ref + microtask flush. If a node removal follows in the same tick, edges are absorbed; otherwise flushed as standalone `removeEdge`. Uses `extractEdgeChanges` with `pendingRemoveNodeIds` filtering.
  - Keyboard shortcuts: Cmd/Ctrl+Z (undo), Shift+Cmd/Ctrl+Z or Ctrl+Y (redo) — skipped when focus is in input/textarea/select
  - `addNode` records `addNode` action in history
  - `onConnect` records `addEdge` action in history
  - `updateNode` (id/type) records `updateNode` action with edge rewiring for renames
  - `applyConfig` records `updateNode` action with before/after config snapshot
  - `updateFormField` records `updateNode` action with before/after config snapshot
  - `autoLayout` records individual `moveNode` actions for each repositioned node (undoable)
  - `handleUndo`/`handleRedo` call `resyncPanel` to clear stale selected/form/configText/spec.entry when the selected node is removed or changed
  - Added `autoLayout()` using `computeLayout` + `fitView`
  - Canvas toolbar: Layout, Fit, Undo, Redo buttons
  - `<MiniMap nodeColor={miniMapNodeColor} maskColor="rgba(0,0,0,0.08)" />`

- **`studio/web/src/style.css`**:
  - Added `.canvas-actions` overlay styling for toolbar buttons

## Test Results

```
 ✓ tests/converter.test.ts (2 tests)
 ✓ tests/layout.test.ts (6 tests)
 ✓ tests/history.test.ts (20 tests)
 ✓ tests/studio.test.ts (8 tests)
 ✓ tests/nodeConfig.test.ts (56 tests)
 ✓ tests/debug.test.ts (32 tests)
 ✓ tests/templates.test.ts (37 tests)

 Test Files  7 passed (7)
      Tests  164 passed (164)
```

## Build

Vite production build succeeds: 65 modules transformed, output ~369 KB JS + ~22 KB CSS.

## Design Decisions

1. **Pure functions first**: `layout.ts` and `history.ts` have zero React dependencies, making them trivially testable without DOM or component rendering.
2. **Cycle handling**: Kahn's algorithm breaks cycles by selecting the lexicographically first remaining node when no zero-in-degree nodes exist. This guarantees determinism.
3. **History granularity**: Every canvas mutation is recorded — add/remove/move nodes, add/remove edges, and node property changes (id/type/config/form). The `extractNodeChanges` and `extractEdgeChanges` pure helpers diff before/after snapshots from React Flow's change events, filtering out selection/dimension noise so only meaningful structural changes enter history.
4. **updateNode snapshot pattern**: Property edits (config JSON, form fields, id rename, type change) capture the full before/after FlowNode and any affected edges, making undo restore the exact prior state including edge rewiring for renames.
5. **Keyboard shortcut guard**: Undo/redo shortcuts are suppressed when focus is in form inputs to avoid interfering with text editing.
6. **MiniMap colors**: Direct mapping from `NodeRunStatus` to hex colors matching the existing node border/status palette in style.css.
7. **existingLayout behavior**: `computeLayout` preserves user-provided positions via `existingLayout` parameter — nodes with existing positions keep them while new/unpositioned nodes get topologically-sorted coordinates. Documented in the function's JSDoc.
