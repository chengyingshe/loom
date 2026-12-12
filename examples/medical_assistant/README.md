# medical_assistant：健康信息助手

这是一个 LOOM 编排示例，定位为**健康信息整理助手，不是诊断工具**。流程为：意图分类 → 红旗症状筛查 gate → 本地知识检索 → 结构化回答。它只读本地 `knowledge_base.json`，不执行写操作；运行预算和 agent journal 会随结果展示。

## 运行

```bash
export PATH="$HOME/.local/bin:$PATH"
uv run python examples/medical_assistant/medical_assistant.py
uv run pytest tests/examples/test_medical_assistant.py -q
```

默认使用零 key 的 `ScriptedModel`。真实模型模式（需要明确授权、会产生外部 API 费用）仅在 `LOOM_REAL_MODEL=1` 时开启：脚本从 `/home/ubuntu/.tryon-prod.env` 内存读取 `SUB2API_BASE_URL` 与 `SUB2API_KEY`，使用 `gpt-5.6-sol`；密钥不打印，也不进入 journal。当前适配器使用标准 OpenAI-compatible Chat Completions；请求会带 Bearer 认证，但不会把个人信息加入 URL 或 payload 之外的标识。

```bash
set -a; . /home/ubuntu/.tryon-prod.env; set +a
LOOM_REAL_MODEL=1 uv run python examples/medical_assistant/medical_assistant.py "发烧两天应该看什么科？"
LOOM_REAL_MODEL=1 uv run python examples/medical_assistant/medical_assistant.py "我有胸痛和呼吸困难"
```

红旗示例会在模型调用前停止常规问答，提示立即联系当地急救服务或前往急诊。任何普通回答也带免责声明：仅供健康信息参考，不能替代医生诊断、检查或治疗。可能原因只作信息，建议由专业人员结合病史、查体和检查结果判断。

## 示例对话

- **用户**：我咳嗽两天，应该看什么科？
  **助手**：可能与呼吸道感染、过敏或刺激有关（仅作信息参考）；可考虑全科/呼吸内科，持续不缓解或出现喘鸣请就医，并附本地演示知识库引用。
- **用户**：胸痛而且喘不上气。
  **助手**：检测到红旗症状，立即联系当地急救服务或前往急诊；不继续普通问答。
- **用户**：这个检查是做什么的？
  **助手**：说明检查用途的一般信息，强调单项结果不能独立确诊，并建议让医生结合病史解释。

## 安全边界与来源

不诊断、不替代医生、不提供个体化处方或剂量调整；不处理急症；不写入文件、数据库或第三方系统。红旗关键词包含胸痛、呼吸困难、意识障碍、严重出血等，命中即 gate。知识库明确标为演示数据，不能当作临床指南。

医学问答的产品设计参考了 [Smart-BE](https://github.com/sari1522/Smart-BE) 中可观察的医学知识检索/问答流程与安全边界思路。该仓库在本环境无法进行匿名只读克隆（GitHub 要求认证），本示例未复制其代码或数据；实现、提示和数据均为 LOOM 自有演示内容。
