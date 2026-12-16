# M3 运行调试深化 — 完成报告（修订版）

## 概述

基于 Runner 真实暂停语义重新实现单步执行、断点暂停/继续、节点 inputs/outputs 和 journal cursor 回放。step/breakpoint 通过后端 Runner `stop_after`/`stop_nodes` 参数驱动，返回真实暂停状态和 checkpoint；journal cursor 回放保留为事件切片查看模式。

## 变更文件

### 后端
- **修改** `src/loom/workflow/runner.py` — `Runner.run()` 新增 `stop_after: int | None` 和 `stop_nodes: set[str] | None` 可选参数
  - `stop_after=N`: 执行 N 个 activation 后保存 checkpoint 并返回 status `"stepped"`
  - `stop_nodes={...}`: 在执行目标节点前保存 checkpoint 并返回 status `"breakpoint"`
  - 默认行为完全不变（两个参数默认 None）
- **修改** `src/loom/studio/server/app.py` — 新增 API 端点和共享 checkpoint store
  - `RunIn` 增加 `stepped: bool` 和 `breakpoints: list[str]` 字段
  - `POST /api/runs/{rid}/step` — 执行一个 activation（stop_after=1）
  - `POST /api/runs/{rid}/resume` — 无约束继续到完成
  - 共享 `MemoryCheckpointStore` 跨 API 调用持久化运行快照

### 前端
- **修改** `studio/web/src/studio.ts` — 新增 `stepRun()`, `resumeRun()`, `startSteppedRun()` API 函数；`breakpoint_hit` 事件映射为 paused
- **重写** `studio/web/src/debug.ts` — 双模式：cursor replay（历史查看）+ `SteppedRunState`（真实 API 步进）
- **修改** `studio/web/src/App.tsx` — "Step mode" 按钮启动 stepped run；暂停时显示 Step/Resume 控件；breakpoint toggle 绑定真实 state
- **修改** `studio/web/src/style.css` — debug UI 样式（保持不变）

### 测试
- **修改** `tests/workflow/test_runner.py` — 新增 3 个 pytest：
  - `test_step_after_executes_exactly_one_activation`
  - `test_stop_nodes_pauses_before_target_node`
  - `test_breakpoint_resume_does_not_rerun_completed_nodes`
- **修改** `tests/studio/test_server.py` — 新增 3 个 pytest：
  - `test_step_executes_one_activation_and_pauses`
  - `test_breakpoint_pauses_before_target_node`
  - `test_step_does_not_rerun_completed_nodes`
- **修改** `studio/web/tests/debug.test.ts` — 新增 12 个 vitest：
  - SteppedRunState 创建/更新/breakpoint toggle
  - breakpointNodeId 提取
  - stepRun/resumeRun/startSteppedRun API 调用验证
  - breakpoint_hit 事件映射

## TDD 证据

### 红灯 → 绿灯
1. 先写 6 个后端 pytest + 12 个前端 vitest，确认全部 FAIL
2. 实现 Runner stop_after/stop_nodes → 3 个 Runner 测试 PASS
3. 实现 server step/resume API + shared store → 3 个 server 测试 PASS
4. 实现前端 API 函数 + SteppedRunState → 12 个 vitest PASS

### 全量测试结果
- **Vitest**: 5 suites, **135 tests all passed**（原 121 + 新 14）
- **Backend pytest**: **31/31 passed**（原 22 + 新 9）
- **TypeScript build**: `tsc -b` clean
- **Vite build**: production bundle OK (363 KB JS, 21 KB CSS)

## 设计决策

1. **最小后端改动**：仅在 `Runner.run()` 签名加两个可选参数，while 循环内加两处检查（breakpoint before execute, step limit after complete），不影响任何现有调用方
2. **共享 checkpoint store**：server 使用 app-scoped `MemoryCheckpointStore`，跨 step/resume API 调用保持运行状态。**限制：仅 app 实例生命周期有效（local/dev tool），重启后丢失；生产环境需持久化 store**
3. **双模式前端**：cursor replay 保留用于历史 journal 查看（纯本地）；step/breakpoint 走真实 API 返回 Runner 暂停事件
4. **不重跑已完成节点**：checkpoint 机制天然保证 done set 持久化，resume 只执行未完成的节点
5. **断点在下一次 stepped run 生效**：不支持运行中动态注入 breakpoint；UI tooltip 明确标注 "applied on next stepped run"

## 清理记录

### Round 1
- 删除 runner step-limit 重复 checkpoint save（done.add 后的 cp.save 已足够）
- Full run 时重置 stepped debug state，避免 cursor 控件被 runId 隐藏
- Server comment 明确 MemoryCheckpointStore 仅 app 生命周期
- UI breakpoint toggle tooltip 标注断点生效时机
- 新增 vitest 文档化 breakpoint 语义

### Round 2
- **Full run 保留 breakpoints Set**：`runWorkflow` 重置 stepped state 时不再清空用户断点
- **Breakpoint 跨 step/resume 持久化**：server 新增 `_run_breakpoints` per-run map
- **新增 pytest**：`test_breakpoint_persists_across_step_calls`

### Round 3
- **A. Breakpoint 死循环修复**：Runner.run() 新增 `skip_breakpoint_once` 参数；server `/step` 检测当前 breakpoint 状态，将暂停节点 ID 作为 `skip_breakpoint_once` 传入，使 step 能越过当前断点继续执行
- **B. Tooltip 精确文案**：改为 "applies to next stepped run; kept across its steps"
- **C. Terminal 状态清理**：`/step` 和 `/resume` 在 completed/failed/stopped/cancelled 时删除 `_run_breakpoints[rid]`，避免无界泄漏
- **D. 提取 `resetSteppedState(prev)` 纯函数**：App.tsx 使用此函数而非内联对象构造；vitest 直接测试该函数验证真实逻辑
- **新增 pytest**：`test_step_past_breakpoint_does_not_loop`、`test_terminal_run_cleans_up_breakpoints`
- **更新 vitest**：`resetSteppedState` 纯函数测试替代手写模拟
