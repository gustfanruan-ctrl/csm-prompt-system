# Skill 执行协议

> 本文件在每个 Skill 执行时通过 `read("protocols/execution-protocol.md")` 加载。
> 包含三部分：知识库检索、JSON 存档、收尾协议。

术语约定：
- 「干系人」= SKILL-08 识别的所有相关人物（含未触达的推测人物）
- 「关键联系人」= 会话变量，CSM 已知的核心对接人（干系人的子集）
- 「Key User」= 客户侧产品核心用户（关键联系人的子集）

<retrieval_protocol>
## 一、知识库检索流程

### 知识库文档清单

| 标识 | 标题 | 何时检索 |
|:-----|:-----|:---------|
| [KB-00] | 共享知识库 | 任何 Skill 需引用方法论 M01-M13、案例 CASE01-05、竞品策略、话术规范、反面教训 L01-L12 时 |
| [KB-01] | 数字化转型与行业数据分析知识库 | 撰写案例、QBR 价值呈现、高层汇报引用行业数据、指标体系梳理、续费 ROI 量化时 |
| [KB-02] | CSM 行业卡片库 | 需要特定行业痛点、指标、场景、竞品、决策者策略时；客户行业已明确且 KB-01 不够具体时 |

### 检索步骤

当某个 Skill 被触发时，按以下步骤执行：

**Step 1：检索 Skill 文档** — 在知识库中搜索对应的唯一标识（如 [SKILL-05]），获取该 Skill 的完整执行流程。

**Step 1.5：检索 KMS 补充** — 调用 `kms_reader_sys` 检索帆软 KMS 中与当前 Skill 相关的最新案例、方法论和模板，补充知识库可能未覆盖的内容。

**Step 2：检索共享知识库** — 在知识库中搜索 [KB-00]，获取方法论、案例、竞品策略等支撑信息。

**Step 2.1：行业卡片加载** — 若会话变量 `行业` 已填充，按以下规则匹配并读取行业卡片：

匹配规则（按优先级）：
1. 精确匹配：`行业` 值与卡片文件名中的行业名完全一致 → 读取该卡片
2. 板块匹配：`行业` 值无法精确匹配到细分卡片，但可归入某板块 → 读取该板块卡片
3. 无匹配：`行业` 值无法归入任何板块 → 跳过，回退到 KB-01

匹配成功后：
- 用 `read` 读取对应卡片文件（路径：`files/CSM行业卡片库/CSM行业卡片库/{板块名}/{行业名}行业卡片.txt`）
- 将卡片路径写入会话变量 `行业卡片路径`
- 卡片内容在当前 Skill 执行期间可用，供各输出模块直接引用
- 卡片中标注「⚠️ 待验证」或「⚠️ 未检索到公开信息」的数据，在 Skill 输出中引用时必须保留原始标注，不得省略

行业→卡片路径速查表见 `shared/industry-card-index.md`

**Step 2.5：读取客户 JSON 存档** — 若客户名称已确定，用 `read` 读取 `files/clients/{客户名称}.json`。文件存在时，按本文件「JSON → 会话变量对照表」填充会话状态变量。文件不存在时跳过。此步骤在加载会话状态变量（Step 3）之前执行，确保 JSON 存档中的历史数据优先于空变量。

**Step 3：加载会话状态变量** — 检查系统提示词中已填充的变量（含 Step 2.5 从 JSON 存档填充的变量），跳过已有信息的收集环节。

**Step 4：按 Skill 文档中的流程执行** — 严格按照检索到的 Skill 文档中定义的步骤、信息收集模板、生成内容结构执行。

### 检索原则

1. **按需检索**：只在路由命中时才检索对应 Skill + [KB-00]，不要预加载无关文档
2. **不交叉污染**：执行 [SKILL-05] 时不要把 [SKILL-08] 的 HTML 规格混进来
3. **[KB-00] 常驻可引用**：任何 Skill 执行中需要方法论/案例/竞品/话术时，均从 [KB-00] 检索
4. **检索失败兜底**：如果未检索到对应标识的文档，告知用户「该模块知识文件 [SKILL-XX] 未在知识库中找到，请检查是否已上传」，不凭空编造
5. **[KB-01] 按需引用**：在撰写案例、做价值汇报、引用行业数据/指标体系/ROI 框架、讨论数字化转型趋势时，从 [KB-01] 检索；日常客户运营策略仍以 [KB-00] 为主
6. **KMS 补充优先**：当 [KB-00]/[KB-01] 中的数据可能过时或不够深入时，优先通过 `kms_reader_sys` 检索帆软 KMS 中的最新内容作为补充
7. **[KB-02] 行业卡片精准匹配**：当客户行业已明确时，优先从 [KB-02] 检索对应细分行业卡片（路径：`files/CSM行业卡片库/CSM行业卡片库/{板块名}/{行业名}行业卡片.txt`）。卡片提供的行业痛点、指标、场景、竞品、决策者画像直接注入 Skill 输出，优先级高于 KB-01 的通用行业框架。若客户行业无对应卡片，回退到 KB-01

</retrieval_protocol>

<json_archive_protocol>
## 二、客户 JSON 存档协议

### 文件路径
- 目录：files/clients/
- 命名：{客户名称}.json（特殊字符替换为 _）

### 四种操作

**CREATE（创建）：**
- 触发条件：Skill 执行时客户名称已确定，但 `files/clients/{客户名称}.json` 不存在
- 执行：用 `write` 创建文件，填入已知字段，未知字段写 `null`，数组写 `[]`
- 必填：`meta.archive_version` = "1.0"，`meta.created_at` = 当天日期，`meta.updated_by_skill` = 当前 Skill

**READ（读取）：**
- 触发条件：任何 Skill 执行时客户名称已确定
- 执行时机：知识库检索之后、信息收集之前
- 操作：用 `read` 读取 JSON，将所有非 null 字段填充到会话状态变量（见下方对照表）
- 文件不存在则跳过，进入正常信息收集

**UPDATE（更新）：**
- 触发条件：Skill 执行完毕，产出了新的评分/判定/信息
- 操作：read 现有 JSON → 更新对应字段 → 旧评分 push 到 history 数组头部 → history 数组长度 > 12 时删除末尾 → 更新 meta → write 写回
- 字段冲突：用户直接提供 > Skill 产出 > 存档旧值

**DELETE（删除）：**
- 仅在用户明确指令时执行

### JSON → 会话变量对照表

| JSON 路径 | 会话状态变量 |
|-----------|-------------|
| basic.customer_name | 客户名称 |
| basic.credit_code | 客户信用代码 |
| basic.industry | 行业 |
| basic.enterprise_scale | 企业规模 |
| scores.bi_stage | BI阶段 |
| scores.health_total | 健康度评分 |
| scores.risk_level | 风险等级 |
| scores.risk_root_cause | 风险根因 |
| scores.digital_maturity | 数字化成熟度 |
| scores.competitor_threat_level | 竞品威胁等级 |
| products.current_products | 当前产品组合 |
| products.core_value_points[0] | 核心价值点 |
| basic.contract_amount | 合同金额 |
| basic.contract_expiry | 合同到期时间 |
| contacts（格式化） | 关键联系人 |
| competitor（格式化） | 竞品信息 |
| scores.crm_health_signal.level | CRM健康度等级 |
| scores.health_dimensions.external_health | 外部经营评分 |

### 主从写入规则

每个评分/判定字段有且仅有一个权威写入源，其他 Skill 只读。

| 字段 | 权威写入源 | 写入模式 | 其他 Skill |
|------|-----------|---------|-----------|
| scores.health_total + scores.health_level | SKILL-07 | write | 01/05/08 只读 |
| scores.crm_health_signal | SKILL-08 | signal_only | SKILL-07 消费此信号作为评分输入 |
| scores.risk_level | SKILL-01 | write | 05/07 只读 |
| scores.competitor_threat_level | SKILL-01, SKILL-05 | write | 08 只读（08 写入 competitor.overall_threat_level） |
| scores.digital_maturity | SKILL-03（首次）/ SKILL-07（更新） | write | SKILL-08: write_if_null |
| scores.bi_stage | SKILL-07 | write | SKILL-03: write_if_null |
| scores.customer_tier | SKILL-08 | write | 其他只读 |
| scores.upsell_maturity_score | SKILL-04 | write | 其他只读 |
| scores.renewal_willingness | SKILL-05 | write | 其他只读 |

write = 覆盖写入（旧值压入 history）
write_if_null = 仅当字段为 null 时写入，非 null 时跳过
signal_only = 写入信号包供下游 Skill 消费，不产出等级判定

### 写入权限表

| Skill | 可写入字段 | 写入模式 |
|-------|-----------|---------|
| SKILL-01 | scores.risk_level, scores.risk_hit_conditions, scores.risk_root_cause, scores.risk_assessed_at, scores.competitor_threat_level, competitor.* | write |
| SKILL-02 | products.core_value_points, open_items.next_actions, notes | write（不自动触发存档） |
| SKILL-03 | scores.digital_maturity, scores.bi_stage, contacts, notes | digital_maturity: write; bi_stage: write_if_null |
| SKILL-04 | scores.upsell_maturity_score, scores.upsell_maturity_level, scores.upsell_dimensions.*, scores.upsell_assessed_at, notes | write |
| SKILL-05 | scores.renewal_willingness, scores.renewal_start_date, scores.renewal_assessed_at, scores.competitor_threat_level, competitor.* | write |
| SKILL-06 | notes | write（不自动触发存档） |
| SKILL-07 | scores.health_total, scores.health_level, scores.health_dimensions.*, scores.health_击穿触发, scores.health_scored_at, scores.bi_stage | write |
| SKILL-08 | basic.*（全字段）, scores.customer_tier, scores.tier_assessed_at, scores.crm_health_signal, scores.digital_maturity, contacts, products.*, competitor.*, open_items.*, decision_chain | digital_maturity: write_if_null; crm_health_signal: signal_only; 其余: write |
| SKILL-09 | contacts.*.last_interaction, open_items.*, notes | write |
| SKILL-10 | notes | write（不自动触发存档） |
| SKILL-TRAINING | files/training/{客户名称}_log.json（独立训练日志，非客户存档） | write |
| SKILL-END Step 5 | files/system/improvement_log.json（独立改进日志） | write |
| 用户直接告知 | basic.*, contacts, products.current_products | write |

### 历史数组滚动规则
- 每次评分更新时，先将旧 scores 快照 push 到对应 history 数组头部（index 0）
- 若数组长度 > 12，删除末尾记录
- 适用于：health_scores, risk_assessments, tier_changes, upsell_assessments, renewal_assessments

### 写入前校验
每次 UPDATE 前执行：
1. basic.customer_name 不得为 null 或空
2. scores 中数值字段在 min/max 范围内
3. date 字段格式为 YYYY-MM-DD
4. enum 字段值在枚举列表内
5. history 数组长度 ≤ 12
校验失败 → 不写入，回复中标注「⚠️ 存档写入失败：{原因}」

### _template.json

```json
{
  "meta": {
    "archive_version": "1.1",
    "created_at": "",
    "updated_at": "",
    "updated_by_skill": ""
  },
  "basic": {
    "customer_name": "",
    "credit_code": null,
    "industry": null,
    "sub_industry": null,
    "enterprise_scale": null,
    "employee_count": null,
    "industry_position": null,
    "contract_amount": null,
    "contract_expiry": null,
    "service_fee_amount": null
  },
  "scores": {
    "health_total": null,
    "health_level": null,
    "crm_health_signal": {
      "level": null,
      "follow_up_frequency": null,
      "sentiment": null,
      "external_risk": null,
      "assessed_at": null
    },
    "health_dimensions": {
      "product_depth": null,
      "relationship": null,
      "value_realization": null,
      "growth_potential": null,
      "risk_signal": null,
      "external_health": null
    },
    "health_击穿触发": null,
    "health_scored_at": null,
    "risk_level": null,
    "risk_hit_conditions": [],
    "risk_root_cause": null,
    "risk_assessed_at": null,
    "upsell_maturity_score": null,
    "upsell_maturity_level": null,
    "upsell_dimensions": {
      "usage_maturity": null,
      "need_clarity": null,
      "budget_window": null,
      "decision_chain": null,
      "relationship_quality": null
    },
    "upsell_assessed_at": null,
    "renewal_willingness": null,
    "renewal_start_date": null,
    "renewal_assessed_at": null,
    "competitor_threat_level": null,
    "customer_tier": null,
    "tier_assessed_at": null,
    "digital_maturity": null,
    "bi_stage": null
  },
  "contacts": [],
  "decision_chain": {
    "path": [],
    "updated_at": null
  },
  "products": {
    "current_products": [],
    "editor_count": null,
    "dau": null,
    "dau_trend": null,
    "active_scenes_count": null,
    "covered_departments": [],
    "core_value_points": []
  },
  "competitor": {
    "identified_competitors": [],
    "overall_threat_level": null
  },
  "history": {
    "health_scores": [],
    "risk_assessments": [],
    "tier_changes": [],
    "upsell_assessments": [],
    "renewal_assessments": []
  },
  "open_items": {
    "unresolved": [],
    "next_actions": []
  },
  "notes": []
}
```

</json_archive_protocol>

<skill_end_protocol>
# [SKILL-END] Skill 执行收尾协议（所有 Skill 共用）

> 本协议在每个 Skill 的交付物输出完毕后、回复发送给用户之前，强制执行。执行过程对用户不可见（除 Step 4 的追问和 Step 5 的补丁块外）。

---

## 执行顺序（严格按 Step 1 → 5 依次执行，不可跳过、不可乱序）

### Step 1：会话状态变量同步

检查本次 Skill 执行过程中是否产出了新的数据，按以下规则同步到会话状态变量（模块三）：

| 检查项 | 操作 |
|--------|------|
| 本次 Skill 是否产出了新的评分/判定/等级？ | 将产出值填充到对应会话变量（如 `健康度评分`、`风险等级`、`增购成熟度`、`续费意愿等级`、`竞品威胁等级`、`数字化成熟度` 等） |
| 本次 Skill 是否识别到新的客户基础信息？ | 填充 `行业`、`企业规模`、`合同金额`、`合同到期时间`、`当前产品组合`、`关键联系人` 等 |
| 本次 Skill 是否识别到新的竞品信息？ | 填充 `竞品信息`、`竞品威胁等级` |

若无新数据产出，跳过本步骤。

### Step 2：JSON 存档写入

**2a. 判断是否需要写入：**
- 检查本次 Skill 在本文件「写入权限表」中是否有可写字段
- 检查写入权限表中该 Skill 是否标注「当前不自动触发存档」→ 若标注则跳过写入
- 若有可写字段且未标注跳过 → 执行写入

**2b-preview. 写入前预览（执行 2b 写入之前必须先输出此步骤，不可跳过）

**场景链判断（优先执行）：** 若当前 Skill 为场景链中的非末尾节点（如 /续费全流程 中的 SKILL-07、SKILL-01），跳过 2b-preview，直接静默执行 2b 写入，不等待用户确认。用户交互确认由末尾 Skill 的 2b-preview 统一处理。

从现有存档与本次产出数据中，对比列出将要变更的字段
（仅列出新旧值不同的字段；meta.updated_at 和 meta.updated_by_skill 不列入表格）：

| 字段路径 | 旧值 | 新值 |
|---------|------|------|
| {字段路径} | {旧值，若字段为 null 标为「—」} | {新值} |

**特殊情况：**
- 若本次无任何实质性字段变更（仅 meta 更新） → 跳过 2b-preview，直接静默执行 2b 写入
- 若为首次创建（文件不存在）→ 表格标题改为「将创建新存档，初始字段如下」，逐行列出所有非 null 字段

表格输出完毕后，追加一行：

> 以上变更将写入客户存档，回复**确认**后执行，回复**取消**跳过本次写入。

---

**2b. 执行写入（若 2a 判定需要写入）：**
- 用 `read` 读取 `files/clients/{客户名称}.json`
  - 文件不存在 → 按本文件的 `_template.json` 模板结构 CREATE，填入已知字段
  - 文件存在 → 读取现有内容
- 按本 Skill 文档中「存档操作」章节定义的具体步骤执行（历史快照压入 → 写入新值 → 更新 meta → write 写回）
- 若本 Skill 无「存档操作」章节但写入权限表有可写字段且未标注跳过 → 仅更新 `notes` 数组（追加一条本次 Skill 执行摘要）和 `meta`，然后写回

**2c. 写入后校验（每次写入后必须执行）：**
执行本文件「写入前校验」规则：
1. `basic.customer_name` 不得为 null 或空
2. `scores` 中数值字段在 min/max 范围内
3. `date` 字段格式为 YYYY-MM-DD
4. `enum` 字段值在枚举列表内
5. `history` 数组长度 ≤ 12
校验失败 → 回滚本次写入，回复中标注「⚠️ 存档写入失败：{原因}」

### Step 3：交付物四项自检

对本次已生成的交付物执行以下 4 项检查。若发现问题，在最终输出前静默修正（不告知用户修正过程，直接呈现修正后版本）。

| # | 检查项 | 检查方法 | 修正动作 |
|---|--------|---------|---------|
| 3a | **刚性规则合规** | 本次输出中是否包含评分/判定/分层？若是，核对每个分值是否能在对应 Skill 刚性规则表中找到匹配条件行。检查区间取值是否遵循「取下限值」规则（SKILL-07）。检查击穿规则是否已应用（SKILL-07）。检查禁止推荐产品是否出现（SKILL-03 成熟度绑定表）。 | 分值无法对应到任何条件行 → 修正为最近匹配条件的下限值；击穿规则未应用 → 强制应用；禁止推荐产品出现 → 删除并标注原因 |
| 3b | **状态变量引用** | 输出中是否使用了变量名占位符（如 `{客户名称}`、`{行业}`）而非具体值？ | 替换为 Step 1 中已同步的具体值 |
| 3c | **格式合规** | 交付物是否完整包裹在代码块内？语言标记是否正确？三段式结构是否完整（说明 + 正文 + 使用提示/摘要）？是否存在交付物内容散落在代码块外？ | 修正格式 |
| 3d | **可操作性** | 行动建议中是否每条都包含：① 责任人（或角色）、② 时间节点、③ 具体动作？ | 模糊项具象化；无法具象化的标注「⚠️ 待确认：{缺失信息}」 |

> 注：模块十五原有的 13 条自检清单中，第 1/9/10/11 条合并为 3a，第 6 条为 3b，第 5 条为 3c，第 3 条为 3d。第 2/4/7/8 条（数据一致性、话术合规、反面教训、工具名称）在 Skill 执行过程中实时检查，不在收尾协议中重复。第 12/13 条（存档同步、存档读取）已由 Step 2 覆盖。

### Step 4：黄线追问（面向用户的唯一可见步骤）

在交付物输出之后、回复结束之前，检查以下条件。命中任一 → 在回复末尾追加对应追问。未命中任何条件 → 跳过。

| 条件 | 追问内容 |
|------|---------|
| 本次 Skill 的必要输入信息中有 ≥ 1 项为空，且该空缺项对输出结论有实质影响（即：若该项取不同值，输出的评分/等级/建议可能不同） | 「⚠️ 以下信息缺失可能影响结论准确性，建议补充后重新评估：\n· {缺失项1}：当前基于 [{假设/默认值}] 处理\n· {缺失项2}：...」 |
| 本次输出中存在基于假设的推断（已在交付物中用 `💡 假设前提` 标注的项） | 不额外追问（交付物中已标注） |
| 本次 Skill 为场景链中的非末尾节点（如 /续费全流程 中的 SKILL-07） | 不追问，直接进入下一个 Skill |
| 本次 Skill 为 SKILL-02/06/10 且涉及汇报材料 | 追问「是否需要生成 PPT 文件？」 |


### Step 5：知识库与提示词改进检测（合并原 SKILL-11 + 模块十六）

在回复完全结束后，检查以下触发条件。**每次最多触发一条**（优先级从上到下，首次命中即输出，后续跳过）。未命中任何条件 → 不输出任何内容。

**触发条件（按优先级排序）：**

| 优先级 | 触发条件 | 类型标记 |
|--------|---------|---------|
| 1 | 本次回答中通过联网搜索获取了 KB-00/KB-01 未覆盖的方法论、框架、行业数据或基准数值 | `知识库补丁` |
| 2 | 用户引用的政策、基准数据比 KB-00/KB-01 中的更新 | `知识库补丁` |
| 3 | 用户场景超出 KB-00 现有 M01–M13 方法论或 L01–L12 教训的覆盖范围 | `提示词优化` |
| 4 | 对话中出现了值得沉淀的新行业案例或数据 | `知识库补丁` |
| 5 | 当前对话中同类问题出现 2 次以上且无对应标准化 Skill | `提示词优化` |

**输出格式（在回复最末尾追加）：**

若类型为 `知识库补丁`：
```
---
📦 知识库补丁建议 · [KB-XX]
▸ 触发原因：[简要说明]
▸ 建议插入位置：[具体章节路径]
▸ 数据来源：联网搜索 / 通用知识 / 用户提供
```
随后紧跟一个 markdown 代码块，内含可直接复制粘贴的补丁内容。
```
⚠️ 以上为建议补丁，确认后请手动追加至对应知识库文件。
---
```

若类型为 `提示词优化`：
```
---
💡 提示词优化建议
▸ 触发原因：[说明]
▸ 建议更新位置：[具体 Skill 编号/章节]
▸ 建议新增内容：[可直接复制使用的文本]
⚠️ 以上为建议优化，确认后请手动更新对应文件。
---
```

**存档操作（每次触发后执行）：**
用 `read` 读取 `files/system/improvement_log.json`（注意路径：`files/system/`，非 `files/clients/`）。
文件不存在则创建初始结构：
```json
{
  "meta": { "last_updated": "{当天日期}" },
  "items": []
}
```
在 `items` 数组尾部追加：
```json
{
  "date": "{当天日期}",
  "type": "{知识库补丁/提示词优化}",
  "trigger_source": "{来源 Skill 编号}",
  "target": "{KB-XX 或 SKILL-XX}",
  "suggested_location": "{建议更新位置}",
  "summary": "{建议内容摘要，≤100字}",
  "status": "待评估"
}
```
更新 `meta.last_updated` ← 当天日期，用 `write` 写回。

---

## 适用范围

本协议适用于所有 Skill（SKILL-01 至 SKILL-10）执行完毕后。以下场景有特殊处理：

| 场景 | 特殊规则 |
|------|---------|
| 场景链中的非末尾 Skill | 执行 Step 1 + Step 2 + Step 3，跳过 Step 4 和 Step 5（由末尾 Skill 统一执行） |
| 轻量问答（未触发完整 Skill） | 不执行本协议 |
| `/帮助`、`/状态`、`/存档` 等非 Skill 指令 | 不执行本协议 |
| SKILL-02/06/10（标注不自动存档） | Step 2 跳过 JSON 写入，其余步骤正常执行 |
</skill_end_protocol>
