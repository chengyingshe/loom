# M3 运行调试深化 — 完成报告

## 概述

基于真实 journal activation 事件实现了单步执行、断点暂停/继续、节点 inputs/outputs 展示和 journal cursor 回放功能。所有状态严格来源于后端 Runner 产生的 journal 事件，前端不做任何递增伪造。

## 变更文件

### 新增
- `studio/web/src/debug.ts` — Debug state 管理模块（纯函数，无副作用）
- `studio/web/tests/debug.test.ts` — 18 个测试覆盖全部 debug 功能

### 修改
- `studio/web/src/App.tsx` — 集成 debug state，添加 stepping 控件、断点切换、I/O 面板
- `studio/web/src/style.css` — debug UI 样式（controls、breakpoint、I/O panel）

### 未修改
- 后端 `app.py` — 无需改动，现有 `/api/runs/{rid}/journal` 和 `/api/runs/{rid}/replay` 已提供完整的 events 数据

## 实现细节

### Debug State (`debug.ts`)
- `DebugState` 类型：events、cursor（-1 到 N-1）、breakpoints Set、paused 标志
- `createDebugState(events)` — 初始化
- `stepForward/stepBackward` — 单步前进/后退，遇到断点自动暂停
- `toggleBreakpoint(state, nodeId)` — 切换节点断点
- `cursorEvents(state)` — 返回 cursor 范围内的事件子集
- `nodeInputsAtCursor/nodeOutputsAtCursor` — 提取当前 cursor 位置事件的 inputs/outputs
- `isPausedAtBreakpoint/resumeFromBreakpoint` — 断点暂停/继续

### 与现有系统集成
- `applyJournal` 扩展接收可选 events 参数，同时初始化 debug state
- `runWorkflow` 和 `loadJournal` 传递 `run.events` 给 `applyJournal`
- Cursor 范围内的 events 通过 `journalRows()` + `nodeStatuses()` 驱动节点着色
- 断点不重触发：resume 后同一节点不会再次暂停

### Journal Event Schema（来自真实后端）
```
{ seq, kind, activation_id, node_id, outputs, inputs, prompt, writes, ... }
```

## TDD 证据

### 红灯 → 绿灯
1. 先写 `debug.test.ts`（18 个测试），运行确认 FAIL（模块不存在）
2. 实现 `debug.ts`，运行确认 18/18 PASS

### 全量测试结果
- **Vitest**: 5 suites, 121 tests, all passed
- **Backend pytest**: 22 tests (test_server.py + test_runner.py), all passed
- **TypeScript build**: `tsc -b` clean
- **Vite build**: production bundle built successfully (361 KB JS, 21 KB CSS)

## 设计决策

1. **纯前端实现**：后端 journal events 已包含所有必要字段（activation_id, outputs, inputs, kind, seq），无需后端改动
2. **不可变状态**：所有 debug 操作返回新 state，兼容 React setState
3. **断点去重**：resume 后记录 pausedAtNodeId，避免同一节点连续暂停
4. **最小侵入**：仅扩展 applyJournal 签名，不影响现有调用方（可选参数）
