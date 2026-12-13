# Workflow P1 Extensions 状态

- 日期：2026-02-06
- 分支：`lane/workflow`
- 同步：已 `git fetch origin && git merge --ff-only origin/main`。
- LOOM harness 实验验证：已运行 `bench/validation_suite.py`；原始 JSON 在 `bench/validation-run.json`，结果/失败项/预注册判读在 `bench/RESULTS.md`。Replay 100/100，崩溃恢复重复写副作用 0，20/20 未审批写拦截，预算一阶探针超支 0；审批载荷一致、context offload、凭据扫描、完整 50 场景门禁、子预算隔离与性能精测明确标为未支持/未测，未冒充通过。
- T14 执行器：Runner 支持注册表按名调用 llm/agent/skill；失败和未注册能力返回结构化终止结果；human 节点暂停并通过 checkpoint + `human_response` 恢复，不重复已完成节点。默认桩明确为确定性注册实现，不冒充真实 LLM。
- 代码导出：`WorkflowSpec.to_source()` / `export_python` / `to_python` 与 Builder 对应入口；导出源码可 `exec` 重建 `WorkflowSpec`，canonical hash 保持一致。
- 本轮 WF-6/WF-3：静态检查扩展为 20 个逐条非法 spec 断言，并补充节点类型、超时与预算边界 error code；WF-5/8 增加节点超时结构化终止、子预算隔离、实际 usage 向上汇总与未用额度退还契约。全量 pytest：103 passed。
- Replay：现有 replay 路径保持确定性，journal 写入按事件顺序恢复 state；WorkflowSpec 增加十类节点 config schema 校验、节点 deterministic 声明与静态 config contract。
- P0 WF-4/5/7/8 加厚：十种节点逐节点确定性事件序列、gate retry 计数上限与 fallback、写节点 intent/outcome 崩溃恢复零重复、暂停-恢复预算不重复结算均有契约测试；全量 pytest：119 passed。
- 崩溃恢复：checkpoint 在每个完成节点后落盘，Runner 新实例可从文件恢复；完成节点不会重复执行。
- 扩展注册表：builtin/catalog/external 三级信任、catalog scope/permissions 收紧、external 默认审批、描述 hash pinning、untrusted output 标记、entry-point discovery 与 manifest。
- 沙箱：`LocalSandbox` 子进程、超时、输出上限、路径白名单；`DockerSandbox` 保留替换接口。
- MCP：依赖零额外依赖的 stdio JSON-RPC client/server，工具发现转 Extension，描述 hash 变化结构化触发重审批；server 暴露 workflow/agent callable。
- Skills：`SKILL.md` frontmatter/body/hash 加载，脚本通过 sandbox 执行。
- coding_agent：接入 `LocalSandbox` 的审批门控 `run_command` 与 `write_file` 工具；审批前不执行，批准后执行，命令拒绝越界路径并结构化返回超时。
- 测试：`UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple uv run --extra dev pytest -x -q` → **52 passed**；新增 `tests/harness/test_coding_agent.py` 4 项真实 sandbox 测试。
- Example3：待用 `python3` 复跑（当前环境无 `python` 命令）；此前 exit 0，`json_matches_fixture: True`。
- `.loom-checkpoints`：已清理。
- PyPI v0.0.1 发布准备：`pyproject.toml` 元数据、`uv build` 构建校验、tag 触发的 Sigstore + Trusted Publishing workflow 已完成；未执行真实上传。
- 用户发布前需完成两步：
  1. 注册/登录 PyPI（https://pypi.org/）。
  2. 在 PyPI 项目设置添加 Trusted Publisher：GitHub owner/repository `chengyingshe/loom`，workflow `release.yml`，environment `pypi`。
- 配置完成后，在仓库推送 tag `v0.0.1` 即可触发发布。
