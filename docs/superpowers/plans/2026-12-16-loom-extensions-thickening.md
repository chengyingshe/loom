# LOOM extensions 加厚实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 `superpowers:subagent-driven-development` 或 `superpowers:executing-plans` 逐任务实现此计划。步骤使用复选框跟踪进度。

**目标：** 在不改变 core 语义的前提下，让 MCP/Skills 真正支持双传输、信任与审批，并通过 extensions 适配层挂载到四个 harness 预设。

**架构：** extensions 内部提供 transport、MCP dispatcher、SkillLoader 和 core Tool adapter；适配器把外部工具的 schema、审批、hash 和不可信结果映射到已有 core `Tool`/`AgentLoop`。MCP HTTP 使用 stdlib，Skills 脚本继续使用现有 sandbox，harness 只增加兼容性参数。

**技术栈：** Python 3.11 asyncio、stdlib HTTP server/client、现有 loom.core Policy/Tool/AgentLoop、pytest-asyncio、ruff。

---

### 任务 1：MCP client 双传输与安全结果边界（M1）

**文件：**
- 修改：`src/loom/extensions/mcp.py`
- 修改：`src/loom/extensions/registry.py`
- 测试：`tests/extensions/test_mcp_hardening.py`

- [ ] 为 stdio 缓存、HTTP fixture、超时/重连、截断和 untrusted 输出写离线失败测试。
- [ ] 运行目标测试确认缺失能力导致失败。
- [ ] 实现统一 transport、发现 TTL/refresh、有限重连、稳定错误码、schema/hash 记录和结果截断。
- [ ] 运行目标测试与现有 MCP example 测试。
- [ ] commit `feat(extensions): harden mcp client transports` 并 push `lane/extensions`。

### 任务 2：MCP server 工具暴露与 server-side approval（M2）

**文件：**
- 修改：`src/loom/extensions/mcp.py`
- 测试：`tests/extensions/test_mcp_server_contract.py`

- [ ] 为 schema、畸形 JSON、未知方法、缺参、副作用未批准、批准参数篡改写失败测试。
- [ ] 实现 JSON-RPC error、真实 schema 推导、Policy 门禁和参数绑定批准。
- [ ] 运行 server 契约测试与 M1 回归。
- [ ] commit `feat(extensions): gate mcp server tools` 并 push。

### 任务 3：Skills 三级信任、pinning 与路径门禁（M3）

**文件：**
- 修改：`src/loom/extensions/skills.py`
- 修改：`src/loom/extensions/registry.py`
- 测试：`tests/extensions/test_skills_hardening.py`

- [ ] 为多行/引号 frontmatter、非法 frontmatter、trust 来源、hash 变更、frontmatter 提权和路径逃逸写失败测试。
- [ ] 实现明确来源信任、content/script hash pin、重审批门禁和目录内脚本解析。
- [ ] 运行 Skills 契约测试和既有 example/registry 测试。
- [ ] commit `feat(extensions): close skill trust loop` 并 push。

### 任务 4：契约覆盖与 Example 5（M4）

**文件：**
- 修改：`examples/05_mcp_and_skills.py`
- 修改：`tests/extensions/test_mcp_and_skills_example.py`
- 可选修改：`pyproject.toml`

- [ ] 补足注入、rug-pull、超时、断连、截断、审批和 sandbox 离线契约测试。
- [ ] 更新 Example 5 展示缓存、rug-pull、trust/pinning 和真实 roundtrip，零 key。
- [ ] 运行 example 测试、pytest 和 ruff。
- [ ] commit `test(extensions): add offline contracts and example` 并 push。

### 任务 5：harness extensions 挂载层（M5）

**文件：**
- 创建：`src/loom/extensions/adapters.py`
- 修改：`src/loom/harness/__init__.py`
- 创建：`tests/extensions/test_harness_extensions.py`
- 创建：`examples/09_harness_extensions.py`
- 修改：`README.md`

- [ ] 为 MCP/Skill 到 core Tool 的 schema、命名空间、审批、hash、渐进披露和不可信标记写参数化失败测试。
- [ ] 实现 adapter；仅添加 `extensions=` 便捷参数，保留既有 `tools=` 行为。
- [ ] 用 ScriptedModel 驱动至少两个预设真实 loop，验证 journal intent/outcome、external 未批准拦截和批准后执行。
- [ ] 更新 README 启用方式并记录 docs 仓待同步片段。
- [ ] 运行 M5 测试、全量 pytest、ruff。
- [ ] commit `feat(extensions): mount mcp and skills into harness` 并 push。

### 任务 6：最终证据检查

- [ ] 检查只存在 `lane/extensions` 的提交，未修改 core/studio/workflow 语义。
- [ ] 运行 `pytest -q` 和 `ruff check .`，记录真实摘要与未验证项。
- [ ] 确认每个里程碑 commit hash、改动文件、推送状态。

