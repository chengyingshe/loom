# LOOM Studio 二期加厚设计

## 范围

在 `lane/studio2` 上扩展现有 Studio 一期，不修改并行 extensions/workflow 线。主要实现集中在 `studio/web`；只有 M3 证明现有后端接口不足时，才在 Studio server 增加最小调试接口。

## M1：节点参数表单

新增按节点类型定义的字段描述和纯函数表单状态层。表单字段严格映射 `src/loom/workflow/nodes.py` 已存在的 config 字段：rule、llm、agent、gate、human、branch、parallel、loop。表单更新只覆盖已知字段并合并保留未知键。JSON 编辑在合法对象时更新同一 config；解析失败时只保留文本和错误，不写入节点。测试覆盖八类节点、未知键 round-trip 和非法 JSON 不丢失。

## M2：模板库

提供四个内置模板及确定性布局：research、approval-loop、data-pipeline、loop-retry。模板数据与加载函数独立于 React，前端测试验证载入和未保存变化确认语义；后端 pytest 使用真实 `validate` 和 `Runner`/审批暂停路径验证模板，不接受只含静态 JSON 的证明。

## M3：运行调试

复用真实 journal 事件作为唯一状态来源。后端增加与现有 `/api/runs` 风格一致的 step/breakpoint 端点（若 Runner 已有能力则只做适配），返回 activation、事件游标、节点输入输出和暂停原因。前端提供单步、继续、断点开关、输入输出面板和游标；游标回放通过后端 replay/事件切片获得状态，不本地伪造完成。

## M4：画布体验

新增确定性的拓扑分层布局，检测到环时使用稳定的节点顺序和层级 fallback。显式 fit-view 操作与快捷键、小地图状态色、基于快照的 undo/redo reducer 覆盖节点/边/config/移动；新编辑清空 redo。

## 错误处理与验证

非法配置显示可读错误且不覆盖有效状态；网络/运行错误进入 status 区域。每个里程碑提交并推送，执行对应 vitest、vite build、后端 pytest；最终再跑完整 pytest、vitest、build 与仓库既有 ruff 检查。
