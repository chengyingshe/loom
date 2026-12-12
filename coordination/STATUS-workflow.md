# Workflow P1 Extensions 状态

- 日期：2026-02-06
- 分支：`lane/workflow`
- 同步：已 `git fetch origin && git merge --ff-only origin/main`。
- T14 执行器：Runner 支持注册表按名调用 llm/agent/skill；失败和未注册能力返回结构化终止结果；human 节点暂停并通过 checkpoint + `human_response` 恢复，不重复已完成节点。默认桩明确为确定性注册实现，不冒充真实 LLM。
- 代码导出：`WorkflowSpec.to_source()` / `export_python` / `to_python` 与 Builder 对应入口；导出源码可 `exec` 重建 `WorkflowSpec`，canonical hash 保持一致。
- Replay：现有 replay 路径保持确定性，journal 写入按事件顺序恢复 state。
- 崩溃恢复：checkpoint 在每个完成节点后落盘，Runner 新实例可从文件恢复；完成节点不会重复执行。
- 扩展注册表：builtin/catalog/external 三级信任、catalog scope/permissions 收紧、external 默认审批、描述 hash pinning、untrusted output 标记、entry-point discovery 与 manifest。
- 沙箱：`LocalSandbox` 子进程、超时、输出上限、路径白名单；`DockerSandbox` 保留替换接口。
- MCP：依赖零额外依赖的 stdio JSON-RPC client/server，工具发现转 Extension，描述 hash 变化结构化触发重审批；server 暴露 workflow/agent callable。
- Skills：`SKILL.md` frontmatter/body/hash 加载，脚本通过 sandbox 执行。
- coding_agent：接入 `LocalSandbox` 的审批门控 `run_command` 与 `write_file` 工具；审批前不执行，批准后执行，命令拒绝越界路径并结构化返回超时。
- 测试：`UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv run --extra dev pytest -x -q` → **52 passed**；新增 `tests/harness/test_coding_agent.py` 4 项真实 sandbox 测试。
- Example3：待用 `python3` 复跑（当前环境无 `python` 命令）；此前 exit 0，`json_matches_fixture: True`。
- `.loom-checkpoints`：已清理。
