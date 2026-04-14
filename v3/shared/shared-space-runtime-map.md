# 主提示词与共享空间部署清单

> 目标：让上线主提示词保持短、稳、少变，把会频繁迭代的协议、Skill、工具契约与知识资产全部放入共享空间按需读取。

## 一、推荐部署方式

### 主提示词（常驻）
上线时只放：`core/main-system.md`

该文件只保留：
- 角色与任务边界
- 路由总规则
- 共享空间读取顺序
- 写入/权限红线
- 输出总规范

### 共享空间（按需读取）
其余文件全部作为共享空间资产使用，由主提示词在运行时按需调用。

---

## 二、共享空间分层

### A. 系统级共享文件（命中 Skill 时优先读取）
- `protocols/execution-protocol.md`
- `protocols/tool-strategy.md`
- `protocols/metric-governance.md`
- `shared/skill-permission-matrix.json`
- `shared/dynamic-prompt-slots.json`
- `shared/tool-result-contract.md`
- `shared/skill-end-checklist.json`

### B. 路由与 Skill 文件（按路由结果读取）
- `prompts/MULTI_AGENT_ROUTER_PROMPT.md`
- `skills/SKILL-01.md` ~ `skills/SKILL-10.md`
- `skills/SKILL-PREVISIT.md`
- `skills/SKILL-ROUNDTABLE.md`
- `skills/SKILL-SYNTHESIS.md`
- `skills/SKILL-TODAY.md`
- `skills/SKILL-TRAINING.md`

### C. 工具契约（按需读取，优先读 tool.json）
- `tools/*/tool.json`
- `tools/*/main.py` 仅在调试或 tool.json 不足时回查

### D. 业务知识与模板（只在需要时读取）
- `shared/industry-card-index.md`
- KB-00 / KB-01 / KB-02
- 行业卡、案例库、模板、参考资料
- 客户 JSON 存档 `files/clients/{safe_name(customer_name)}.json`

---

## 三、默认加载顺序

### 1. 自然语言路由阶段
1. `core/main-system.md`（主提示词常驻）
2. `prompts/MULTI_AGENT_ROUTER_PROMPT.md`
3. 当前会话中的客户名称 / 最近上下文

### 2. 命中 Skill 后
1. `protocols/execution-protocol.md`
2. `protocols/tool-strategy.md`
3. `protocols/metric-governance.md`
4. `shared/skill-permission-matrix.json`
5. `shared/dynamic-prompt-slots.json`
6. `shared/tool-result-contract.md`
7. `shared/skill-end-checklist.json`
8. `skills/SKILL-XX.md`
9. `files/clients/{safe_name(customer_name)}.json`（客户已知时）
10. 按需再读 KB / 行业卡 / `tools/*/tool.json`

### 3. 场景链切换 Skill 时
必须重新读取：
- 当前 Skill 文档
- 三份 protocols
- 权限矩阵 / checklist / tool contract
- 客户 JSON 运行态上下文

---

## 四、哪些内容不要塞进主提示词

以下内容不要放进上线主提示词正文：
- 全量 Skill 细则
- 全量工具 schema
- 全量枚举表 / 数值范围表 / metric groups
- 行业卡全文、案例全文、知识库正文
- Python 工具实现代码
- 长 checklist 与长帮助菜单

原因：这些内容长、变动频繁、污染上下文，适合共享空间按需读取。

---

## 五、迁移建议

1. 将 `core/main-system.md` 配置为站点主提示词
2. 保留 `system-prompt.md` 作为全量设计参考/编辑底稿，不再建议直接作为上线主提示词
3. 共享空间对模型开放读取：`protocols/`、`shared/`、`prompts/`、`skills/`、必要的 `tools/*/tool.json`
4. 若共享空间权限有限，优先保证系统级共享文件与当前命中的 Skill 文件可读
