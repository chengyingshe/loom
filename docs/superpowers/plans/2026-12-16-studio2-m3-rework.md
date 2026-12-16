# LOOM Studio M3 返工实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development 逐任务实现此计划。

**目标：** 让真实 Runner journal 携带节点 inputs，并让所有运行态（含 stepped 完成/暂停）支持可拖动游标回放与 Properties 断点设置。

**架构：** Runner 在执行节点时记录已经解析的 `mapped` 输入到完成事件；前端 cursor 只消费真实事件，range/Prev/Next 共用同一不可变 cursor 更新函数。Stepped 状态保留完整事件，游标展示条件不再依赖 runId；断点设置同时更新 cursor replay 与下一次 stepped run 的断点集合。

**技术栈：** Python Runner/Journal、pytest、React 18、TypeScript、Vitest、Vite。

---

### 任务 1：真实 journal inputs

**文件：**
- 修改：`src/loom/workflow/runner.py`、`src/loom/workflow/journal.py`
- 修改：`tests/workflow/test_runner.py` 或 `tests/studio/test_server.py`
- 修改：`studio/web/src/studio.ts`、`studio/web/src/debug.ts`
- 测试：`studio/web/tests/debug.test.ts`、`studio/web/tests/studio.test.ts`

- [ ] 写真实 Runner 执行测试：节点 inputs 通过 ValueRef 映射后，journal 完成事件含正确 inputs；禁止手工伪造事件。
- [ ] 运行后端测试确认红灯。
- [ ] 以最小字段扩展 journal outcome/Runner，保持旧事件兼容。
- [ ] 补前端 cursor 输入输出派生测试，验证不同游标显示不同节点数据。
- [ ] 运行相关 pytest 与 Vitest，提交 `fix(studio): record real journal inputs for M3 rework`。

### 任务 2：游标滑杆与 Properties 断点

**文件：**
- 修改：`studio/web/src/App.tsx`、`studio/web/src/debug.ts`、`studio/web/src/style.css`
- 测试：`studio/web/tests/debug.test.ts` 或新增 `studio/web/tests/m3-rework.test.ts`

- [ ] 写失败测试：range onChange 移动 cursor；stepped 完成/暂停仍显示游标；Properties 断点开关更新 stepped breakpoint 集合。
- [ ] 运行前端测试确认红灯。
- [ ] 接入 range、Prev/Next、stepped latest events 的统一 cursor；Resume/Step 后游标回到最新。
- [ ] 在 Properties 面板加入断点 toggle，跑前设置并沿用既有 startSteppedRun API。
- [ ] 运行前端 Vitest 与 build，提交 `fix(studio): complete M3 journal cursor and breakpoint controls`。

### 任务 3：返工审查与发布验证

- [ ] 独立审查两次提交，确认无伪造 journal、无 runId 隐藏游标、后端字段兼容。
- [ ] 运行 `uv run --with pytest --with pytest-asyncio --with fastapi --with httpx pytest -q tests/studio tests/workflow/test_runner.py`。
- [ ] 运行 `cd studio/web && npx vitest run && npm run build`。
- [ ] 检查工作树、远端分支和提交范围，只 push `origin/lane/studio2`。
