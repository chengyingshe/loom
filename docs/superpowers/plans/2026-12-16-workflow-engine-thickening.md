# Workflow 引擎加厚实现计划

> **面向 AI 代理的工作者：** 使用 workflow 实现与验证步骤；每个里程碑独立提交。

**目标：** 在 workflow 层补齐 checkpoint 恢复、parallel join、预算细分和 journal 时间旅行，同时保持 core 公共语义不变。

**架构：** checkpoint 使用 append-only JSONL 和 canonical spec hash；pending write 先持久化 intent，再合并状态，恢复按 activation id 幂等消费。Runner 负责 join/retry、预算事件和 replay/fork，Journal 保持只读父轨迹。

**技术栈：** Python 3.11+、Pydantic、pytest、pytest-asyncio、ruff。

---

### 里程碑 1：Checkpoint 恢复闭环

- [x] 增加损坏 checkpoint 结构化错误与内存快照隔离。
- [x] pending write intent 先落盘、恢复不重复执行，spec hash 不匹配拒绝执行。
- [x] 增加恢复契约测试。

### 里程碑 2：Parallel join 与 gate retry

- [x] all/any/quorum join、提前满足后的取消标记、skip 和 retry 回边。
- [x] 增加 join/retry 契约测试。

### 里程碑 3：预算细分

- [x] workflow journal 记录 reserve/settle/release/exceeded 事件。
- [x] 子 workflow 预算 envelope 与父账本结算，支持 budget_override 续跑（override 为整树重新授权上限、按父级 headroom 传导子 envelope；子分配记录持久化于父 checkpoint，结算只结增量，重复续跑账本不增长）。

### 里程碑 4：时间旅行

- [x] Journal digest/fork/replay_to 与 Runner replay/fork API。
- [x] 增加前缀回放、非法边界和父子日志隔离测试。

### 验证

- [x] `pytest tests/workflow -q` — 74 passed（2026-12-16 接管收尾后，含子预算 override 续跑与 downstream 真完成 retry 回归测试）。
- [x] `pytest -q`（合并 main 1c6c9ed 后）— 372 passed, 1 failed；唯一失败为 extensions sandbox 测试，main 基线同环境同样失败（沙箱找不到 python），与本线无关。
- [x] `./.venv/bin/ruff check src tests` — All checks passed。
- [x] 跳过项为现有环境/集成条件测试；未引入真实模型、网络或长 sleep 依赖。
