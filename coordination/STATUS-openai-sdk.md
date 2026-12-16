# OpenAI SDK lane status

- **接口：** `OpenAICompatibleModel` 的构造参数、`from_env()` 环境变量和 `complete()` 事件语义未改变；保留了 `transport` 注入参数兼容旧调用方，并新增 SDK-shaped `client` 注入用于测试。
- **实现：** 默认路径改为官方 `openai.AsyncOpenAI.chat.completions.create`；保留工具 schema 的 `name`/`description`/`parameters` 限制及 tool-call 历史 ID 重建。
- **依赖：** 运行时新增 `openai>=1.30`；`openai` extra 指向官方库；dev extra 保留 RSI 所需 `httpx` 并加入 OpenAI SDK。`uv.lock` 已使用 `UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple` 更新。
- **测试证据：** `uv run --extra dev pytest -q`：424 passed；`uv run ruff check .`：通过；`PYTHONPATH=src uv run python examples/01_hello_agent.py`：通过（zero-key scripted mode）。
- **文档待同步：** docs 仓中英教程的模型适配/依赖页面（建议检索 `OpenAICompatibleModel`、provider/model setup、installation/dependencies 页面）；本 lane 未跨仓修改 docs。
