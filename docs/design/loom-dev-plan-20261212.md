# LOOM 完整开发计划

日期：2026-12-12。制定方式：6 个规划 Agent 并行分工（Core / Workflow IR / Harness+扩展 / Studio / 验证评测+sell 接入 / 工程化发布），本文为汇总定版。
依据：PRD `loom-prd-20261212.md`、完整设计 `loom-complete-design-20261212.md`、IR 详设 `loom-workflow-ir-design-20261212.md`、评测计划 `loom-benchmark-plan-20261212.md`。

---

## 0. 总览

| 工作流 | 估时（人日） | 阶段 | 关键产出 |
|---|---|---|---|
| Core 内核 | 58–68 | P0（1–6 周） | loop/Tool/Policy/Budget/Journal/审批/重放，<3000 行单依赖 |
| Workflow IR | 约 57.5 | P0（1–6 周） | spec/校验器/Runner/checkpoint/Builder/代码导出 |
| Harness+扩展 | 约 62 | P1（7–10 周） | 四预设/middleware 栈/MCP/Skills/三级信任/沙箱 |
| Studio | 约 58 | P2（11–14 周，fixture 提前抢跑） | AST 导入/画布/导出脚本/调试/审批收件箱 |
| 验证+评测+sell 接入 | 46–58 | 全程 | 7 Examples/loom-bench/SWE-bench 对比/sell 建联接入 |
| 工程化+发布 | 约 28.5+持续 | 全程 | monorepo/CI 质量门/文档站/v0.1.0/冷启动 |
| **合计** | **约 310–330** | **14 周 + 发布** | |

执行形态假设：用户定版决策 + Muse 规划/验收 + 服务器 Claude 执行者并行实现（既有开发范式）。人日为专注开发量，多执行者并行可压缩日历；关键路径不可压缩部分约：接口冻结→Loop→Journal→审批恢复（Core）与 Runner→暂停恢复（Workflow）两条链，P0 六周为硬窗口。

贯穿原则：Examples 先行冻结 API；接口契约先行、fixture 并行开发；每阶段出口以 Example 全绿+验收门为准，不以代码量为准；砍单纪律守门。

## 1. 阶段计划

### P0 Core+Workflow（第 1–6 周）

**第 1 周：契约冻结与奠基**
- Example 1/2/3 编写评审，公共 API 冻结（M0/M-C1）
- 建仓 chengyingshe/loom（公开）、uv monorepo、CI 骨架、**loomai 0.0.1 占位发布抢名**
- bench 预注册文档打 tag
- Core：基础类型/事件/RunContext/Model 协议+ScriptedModel
- Workflow：spec 模型/节点 schema/表达式语言启动

**第 2 周：静态面成形**
- Core：Tool 契约、Registry 白名单、Budget 账本
- Workflow：canonical/hash、注册表接口、状态/reducer；IR 冻结里程碑 M-WF1
- CI 质量门：Examples 进 CI、core 体量/依赖门、安全 CI
- Studio：ST-00 契约冻结后 fixture 抢跑（画布转换层）

**第 3 周：最小闭环**
- Core：Policy、middleware 钩子、Loop 状态机、Agent API → **Example 1 跑通**
- Workflow：17 条校验器、预算账本、Journal/checkpoint；M-WF2 校验可用，**Core 六接口冻结硬截止**
- 文档站骨架上线（loom.maxime-she.site 双语）

**第 4 周：编排可跑**
- Workflow：Runner 调度、并行/loop、重试回跳、确定性节点执行器；M-WF3
- Core：Journal/Checkpoint 落地
- Studio：画布可编辑里程碑 M1（拖拽搭 Example 3、编辑即校验）

**第 5 周：恢复闭环**
- Core：Deferred 审批 → **Example 2 跑通**；replay/fork
- Workflow：暂停恢复与崩溃矩阵、llm/agent/skill 执行器、human 节点；M-WF4
- 真实模型适配（OpenAI-compatible）、AG-UI 映射

**第 6 周：P0 验收**
- Builder API+代码导出、Example 3 双入口同 hash、杀进程零重跑、replay 100 次一致
- loom-bench 工程套件进 CI、SWE-bench 抽样 50 题冒烟
- alpha 版发布（0.1.0aN）；P0 出口门全绿才宣布完成

**P0 出口标准**：Example 1–3 全绿；core <3000 行单依赖；崩溃注入写副作用零重复；未审批写执行为 0；预算超支≤单次调用粒度。

### P0 后立即：sell 建联自用接入（约 3 周，与 P1 并行）

- SELL-1 建联 WorkflowSpec 建模+工具注册（3 人日）
- SELL-2 证据 gate 与增量保存可靠性（2.5）——修首跑误拦痛点
- SELL-3 预算执法与续跑（1.5）
- SELL-4 合规 gate+人工确认+发送安全（3）
- SELL-5 真实批次验收与审计（2）：PRD §5.3 六条全过
- SELL-6 灰度切换与回滚演练（1）；服务器2 串行保生产

### P1 Harness+扩展（第 7–10 周）

双线并行：
- A 线：middleware 协议→官方栈（planning/filesystem/summarization/usage/keypool/tracing）→子 agent 委派→deep/research 预设→Example 4
- B 线：扩展注册表→三级信任→沙箱→MCP client+hash pinning→Skills 加载/沙箱执行→MCP server→coding 预设→Example 5
- 评测：SWE-bench 抽样扩至 100–200 题六家全对比、τ-bench、GAIA/BFCL、长任务组
- 包拆分/extras 发布、文档指南页滚动

**P1 出口**：Example 4/5 真模型验收；发布级对比表（均值±方差、成本透明）；sell 建联已在 LOOM 上运行。

### P2 Studio（第 11–14 周，fixture 开发已提前）

- 双向通道：AST 导入（Builder 一等+模式识别+不透明降级）→画布→导出脚本往返无损（M2）
- 运行调试（着色/轨迹/fork）、审批收件箱、发布 API/MCP（M3）
- E2E 验收、陌生人可用性、自托管打包（M4）
- 评测：编排/可视化对比（含 Dify 操作步数小样本研究）

**P2 出口**：Example 6 全绿；sell 建联代码导入出图；陌生人拖拽搭 Example 3 并导出独立运行。

### P3 发布（第 14 周后）

- 发布门清单：API 冻结、Example 1–6 全绿、bench 预注册复跑、文档双语、sell 脱敏轨迹、安全审计
- v0.1.0：tag→Sigstore→PyPI Trusted Publishing→GitHub Release→文档版本
- 双语发布包同日投放（Show HN/X + 中文深文/掘金/知乎/小红书文案先确认）
- 发布后 2 周冷启动复盘、0.2 路线图

## 2. 关键路径与并行编排

```
Example/API 冻结 ─▶ Core Loop ─▶ Journal ─▶ 审批恢复 ─▶ P0 验收 ─▶ sell 接入 ─▶ 发布证据
                 └▶ Workflow Runner ─▶ 暂停恢复 ─┘
并行泳道：工程化/CI/文档（全程）· Studio fixture 抢跑（第2周起）· bench 预注册与工程套件
          Harness/扩展双线（P1）· 评测机器运行与人工分析错峰
```

- 外部硬依赖：Core 六接口（Model/Tool/Policy/Budget/Deferred/Journal）第 3 周前冻结，否则 Workflow 执行器与 Harness 停滞——第 1 周先出接口桩+ScriptedModel 对桩开发。
- 资源约束：sell 在服务器2（1.9G）与生产串行；SWE-bench 机器运行与 sell 真实批次错开；模型费用预算先批后跑。

## 3. 里程碑总表

| 里程碑 | 时点 | 判据 |
|---|---|---|
| M0 API 冻结+抢名 | 第 1 周 | Example 1–3 评审过、loomai 0.0.1 上 PyPI、bench 预注册 |
| M1 Example 1 跑通 | 第 3 周 | 零 key+真模型双跑、预算结构化终止 |
| M2 P0 验收 | 第 6 周 | Example 1–3 全绿、崩溃零重复、replay 一致、工程套件进 CI |
| M3 自用验证 | P0 后约 3 周 | sell 建联六条标准全过、切换演练完成 |
| M4 P1 出口 | 第 10 周 | Example 4/5 全绿、发布级对比表 |
| M5 P2 出口 | 第 14 周 | Example 6 往返无损、陌生人可用性通过 |
| M6 v0.1.0 发布 | P3 | 发布门全勾、双语投放、原始数据开源 |

## 4. 各工作流任务索引

详细任务表（ID/依赖/产出/验收/估时）在六份分计划中，汇总要点：

- **Core（C01–C22）**：契约冻结→类型/事件/上下文/模型→Tool/Registry/Policy/Budget→middleware 钩子→Loop→Agent API→Journal/Checkpoint/审批/重放→真实模型/AG-UI→故障注入硬化→文档冻结。完成定义 10 条。
- **Workflow（WF-T01–T20）**：spec/表达式/canonical/注册表→校验器/状态/预算→journal/checkpoint→Runner 调度/并行 loop/重试回跳/暂停恢复→执行器→Builder/代码导出→Example 3/语义套件/Layout 预留。
- **Harness+扩展（M/H/S/E/X）**：middleware 协议与官方栈、子 agent 委派、四预设、沙箱、注册表与三级信任、MCP client/server+pinning、Skills 加载/执行、Example 4/5。砍单线：Docker 沙箱/memory/tracing 可后置，信任与门禁不可砍。
- **Studio（ST-00–ST-23）**：契约冻结→地基（数据层/API）→画布（转换层为命门）→AST 导入→导出→运行调试→审批收件箱/发布→E2E。双人约 6–7 周，fixture 抢跑落进 P2 窗口。
- **验证（EX/BENCH/SELL）**：7 Examples 编写验收、bench 预注册+工程套件六组+SWE-bench 冒烟到全对比、sell 接入六任务。
- **工程化（ENG-01–30）**：建仓抢名、CI 五门（基础/Examples/体量/轨迹/安全）、版本迁移政策、文档站双语、发布流水线、冷启动。

## 5. 风险总表（跨工作流）

| 风险 | 对策 |
|---|---|
| Core 接口迟冻结连锁阻塞 | 接口桩先行、第 3 周硬截止、契约版本 bump |
| 范围膨胀/单人维护面 | 砍单清单守门、lockstep 版本、extras 优先拆包、Studio 严守三屏 |
| 恢复/审批语义做假（内存冒充跨进程） | 崩溃注入+杀进程验收为出口门，不达标不宣布完成 |
| AST 导入识别率不足 | 语料先行、不透明如实标注、Builder 通道保往返、sell 代码作第一语料 |
| 沙箱逃逸/供应链 | 逃逸用例先行、external 三件套（审批+沙箱+hash）、Trusted Publishing+Sigstore |
| 评测噪声与成本 | 预注册、抽样注明、方差报告、费用先批 |
| sell 合规与生产资源 | 红线不变逐封确认、灰度回滚、服务器2 串行保生产 |
| 同名商标/搜索混淆 | 抢名、固定品牌语境、自有域名文档站 |
| 冷启动无人问津 | 数据先行、真实案例、双语双渠道、预期管理 |

## 6. 启动清单（第一周）

1. 写 Example 1/2/3 脚本并评审冻结 API
2. 建仓 chengyingshe/loom + uv monorepo + CI 骨架
3. loomai 0.0.1 占位发布（ScriptedModel hello 可跑）
4. bench 预注册文档
5. Core/Workflow 接口桩与 ScriptedModel
6. Studio ST-00 契约冻结
