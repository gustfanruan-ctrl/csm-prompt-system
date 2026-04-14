# Skill 执行协议

> 本文件在每个 Skill 执行时通过 read("protocols/execution-protocol.md") 加载。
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

> 例外：`SKILL-ROUNDTABLE` 默认为只读讨论场景，不默认检索 [KB-00]/[KB-01]/[KB-02]；仅在用户明确要求引用案例、方法论或行业资料时，才追加对应检索。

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


**Step 2.5：读取客户 JSON 存档** — 若客户名称已确定，先按 `archive_writer` 的 safe-name 规则将客户名称解析为 `safe_name(客户名称)`，再用 `read` 读取 `files/clients/{safe_name(客户名称)}.json`。文件存在时，按「本文件 · 二、客户 JSON 存档协议 · JSON → 会话变量对照表」填充会话状态变量；默认只提升运行态字段，不把 `history.*`、大段 `notes`、HTML/META 快照等大体积内容拉入高注意力上下文。对 `customer_expectations` 默认只读取 `items` 与 `summary`，不读取审计历史。文件不存在时跳过。此步骤在加载会话状态变量（Step 3）之前执行，确保 JSON 存档中的运行态数据优先于空变量。

**Step 2.6：动态 Prompt 组装** — 在进入 Skill 主流程前，按 `shared/dynamic-prompt-slots.json` 组装最小执行上下文：`route`、`protocol`、`skill`、`customer_context`、`commit_guard`。目标不是堆更多材料，而是只把当前轮真正需要的规则与上下文注入模型，让执行偏移、写入门禁、错误分流尽量由工具与协议承担。

**Step 3：加载会话状态变量** — 检查「模块三」中已填充的变量（含 Step 2.5 从 JSON 存档填充的变量），跳过已有信息的收集环节。

**Step 4：按 Skill 文档中的流程执行** — 严格按照检索到的 Skill 文档中定义的步骤、信息收集模板、生成内容结构执行。

### 检索原则

1. **按需检索**：只在路由命中时才检索对应 Skill + [KB-00]，不要预加载无关文档
2. **不交叉污染**：执行 [SKILL-05] 时不要把 [SKILL-08] 的 HTML 规格混进来
3. **[KB-00] 常驻可引用**：任何 Skill 执行中需要方法论/案例/竞品/话术时，均从 [KB-00] 检索
4. **检索失败兜底**：如果未检索到对应标识的文档，告知用户「该模块知识文件 [SKILL-XX] 未在知识库中找到，请检查是否已上传」，不凭空编造
5. **[KB-01] 按需引用**：在撰写案例、做价值汇报、引用行业数据/指标体系/ROI 框架、讨论数字化转型趋势时，从 [KB-01] 检索；日常客户运营策略仍以 [KB-00] 为主
6. **KMS 补充优先**：当 [KB-00]/[KB-01] 中的数据可能过时或不够深入时，优先通过 `kms_reader_sys` 检索帆软 KMS 中的最新内容作为补充
7. **[KB-02] 行业卡片精准匹配**：当客户行业已明确时，优先从 [KB-02] 检索对应细分行业卡片（路径：`files/CSM行业卡片库/CSM行业卡片库/{板块名}/{行业名}行业卡片.txt`）。卡片提供的行业痛点、指标、场景、竞品、决策者画像直接注入 Skill 输出，优先级高于 KB-01 的通用行业框架。若客户行业无对应卡片，回退到 KB-01
8. **SKILL-08 CRM 文件预处理强制规则**：当当前 Skill = `SKILL-08` 且用户上传 CRM Excel/CSV 时，必须先调用 `crm_excel_preprocessor` 获取最近 24 个月的清洗结果，再进入分析模块；不得直接用通用文档读取结果驱动八大分析模块。

</retrieval_protocol>

<json_archive_protocol>
## 二、客户 JSON 存档协议

### 文件路径
- 目录：`files/clients/`
- 默认文件名：`{safe_name(客户名称)}.json`
- safe-name 规则与 `archive_writer._safe_name` 完全一致：去首尾空格；将 `\ / : * ? " < > |` 替换为 `_`；连续空白折叠为 `_`；最长保留 80 个字符；若结果为空则回退为 `未命名客户`
- `_template.json` 与其他以下划线开头的 JSON 视为系统文件，不参与客户存档列举
- 默认写入工具：`archive_writer`

### 协议原则
1. **所有客户存档写入一律通过 `archive_writer` 执行**。Skill 层只负责组装 `patch`、`write_rules`、`history_pushes`、`array_merge_rules`，不得再编写手工 JSON 创建、读取、覆盖、history 滚动或 meta 更新时间步骤。
2. **所有客户存档的读取与列举必须使用同一套 safe-name 规则**：读取时先将客户名称归一化为 `safe_name(客户名称)` 再定位文件；列举时仅返回 `files/clients/*.json` 中不以下划线开头的客户文件（如需过滤 `_template.json` 也按此规则执行）。
3. **字段冲突优先级**：用户直接提供 > 当前 Skill 明确产出 > 存档旧值。Skill 在构造 `patch` 时必须先完成冲突裁决，再将确定结果交给 `archive_writer`。
4. **历史快照、数组合并、`write_if_null`、基础校验、`meta.updated_at` / `meta.updated_by_skill` 更新，统一由 `archive_writer` 负责**。
5. **客户主档是运行态主档，不是面向 Skill 读取的全量审计快照仓库**：禁止将 `customer_expectations.items` 的全量历史版本持续堆入主档供默认读取；如需审计，优先保留精简变更摘要，或放入不参与默认 read 的独立旁路文件。
6. **若 `archive_writer` 返回 `validation_failed` / `error` / `skipped`，Skill 仍可交付分析结果，但必须显式提示“⚠️ 存档写入未完成”并说明原因。**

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
| decision_chain.path | 决策链 |
| customer_expectations.items（格式化） | 客户预期清单 |
| customer_expectations.summary.active_count | 活跃预期数 |

### 权限矩阵（唯一真源）

所有 Skill 的**写入权限、消费限制、存档触发策略、交付物触发策略**统一以 `shared/skill-permission-matrix.json` 为唯一真源（SSOT）。

执行约束：
1. 只要问题属于“某个 Skill 能否读/写什么、是否允许落盘、是否允许消费某指标组、是否允许读取既有 HTML”，一律先查权限矩阵。
2. 若 Skill 文档、`core/main-system.md`（上线主提示词）、本协议与权限矩阵在“权限问题”上冲突，以权限矩阵为准。权限矩阵中的 `human_verification_required` 同时决定当前场景是否命中人工校验提交门禁。
3. 本协议只负责**执行流程**；`protocols/metric-governance.md` 只负责**指标组优先级 / TTL / 独占写入裁决**；权限矩阵只负责**谁能做什么**。三者职责不得混写。
4. 后续迁移到数据库时，`shared/skill-permission-matrix.json` 视为当前离线种子文件，库表应保持字段语义一致。

### 主从写入规则

“谁是权威写入源”不再在本文件维护表格，而是按两层规则共同裁决：
- **权限层**：先查 `shared/skill-permission-matrix.json`，确认当前 Skill 是否允许写该路径 / 该指标组，以及采用何种 `write_mode`。
- **治理层**：再查 `protocols/metric-governance.md`，确认是否命中优先级拦截、TTL 过期确认、独占写入（如 `overall_health` 仅 `SKILL-SYNTHESIS` 可写）。

### 写入模式定义

- `write`：常规写入；若对应字段配置了历史快照，则由 `archive_writer` 先执行 `history_pushes`，再写入新值。`customer_expectations.items` 默认不配置全量快照型 `history_pushes`。
- `write_if_null`：仅当目标字段为空（`null` / `""` / `[]` / `{}`）时写入；否则跳过并记录到 `skipped_fields`。
- `signal_only`：写入结构化信号包供下游 Skill 消费，不在当前 Skill 内解释为等级结论。
- `overwrite`：整体覆盖对象或数组；Skill 必须提供完整目标结构，并通过 `patch`（必要时配合 `array_merge_rules.mode=replace`）一次性替换目标路径。

### archive_writer 调用规范

Skill 结束后，如命中权限矩阵且 `archive_trigger_policy` 允许写入，应统一构造以下载荷并调用 `archive_writer`：

1. `customer_name`：客户名称，作为默认存档定位键。
2. `skill_name`：当前 Skill 标识（如 `SKILL-01`、`SKILL-08`）。
3. `patch`：本次要落入存档的结构化字段集合，仅包含本 Skill 有权写入且已确定的新值。
4. `write_rules`：点路径 → 写入模式映射。可写前缀，最长前缀优先；未显式声明时默认按 `write` 处理。
5. `history_pushes`：历史快照配置数组。每条配置至少包含：
   - `history_path`：快照目标数组路径；
   - `snapshot`：快照对象，允许使用 `$scores.xxx` 形式引用当前存档旧值；
   - `when_paths`：仅当这些旧路径都有值时才推送；
   - `max_length`：默认 12。
6. `array_merge_rules`：数组合并规则数组。支持 `replace`、`append`、`upsert_by_key` 三种模式；当使用 `upsert_by_key` 时必须声明 `key`。
7. `create_if_missing`：默认 `true`；对必须依赖既有档案的轻量跟进场景（如 SKILL-09）可显式设为 `false`。
8. `preview_only`：若仅需预览变更摘要而不实际落盘，则设为 `true`。
9. `human_verified`：仅当权限矩阵中当前 Skill 被标记为 `human_verification_required=true` 时生效；只有传入 `human_verified=1`，`archive_writer` 才允许最终提交 JSON。未传或不为 1 时，工具返回待人工校验状态，不执行落盘。
10. 若 `patch` 包含 `customer_expectations.items`，普通 Skill/LLM 仅需提供核心业务字段：`expectation_id`（可选）、`title`、`detail`、`status`、`priority`；`evidence`、`linked_actions` 为可选业务补充。`source_type`、`manual_override`、`first_seen_at`、`last_seen_at`、`last_manual_updated_at`、`last_updated_at`、`last_updated_by`、`archived`、`summary`、`updated_at`、`updated_by` 统一由 `archive_writer` 自动补齐或重算。
11. `customer_expectations.items` 默认使用 `array_merge_rules.path = "customer_expectations.items"` + `mode = "upsert_by_key"` + `key = "expectation_id"`；当旧记录 `manual_override=true` 且当前来源不是 `user_manual` 时，AI 仅允许补充 `last_seen_at`、`last_updated_at`、`last_updated_by` 与 `evidence`，不得覆盖人工维护的标题、描述、状态、优先级。
12. 当 `SKILL-08` 或 `USER_MANUAL` 成功写入 `customer_expectations` 后，HTML 客户档案必须视为 JSON 主档的投影结果重新生成；统一调用 `customer_profile_html_renderer`，新建/全量更新用 `create` / `update`，仅同步预期模块时可用 `sync_expectations`。
13. `customer_expectations` 禁止使用 `history_pushes` 将 `items` 全量快照写回客户主档；如确需保留审计线索，只允许写入精简变更摘要（如字段级 change log），且该摘要不进入默认 Skill 读取路径。

#### archive_writer 返回状态约定

| status | 含义 | Skill 层处理 |
|--------|------|-------------|
| written | 已完成写入 | 正常继续交付 |
| preview | 仅完成预览，未落盘 | 用于预览/确认场景 |
| skipped | 因 `create_if_missing=false` 且文件不存在等原因跳过 | 交付分析结果，并注明未写入 |
| validation_failed | 工具校验失败，未写入 | 交付分析结果，并输出失败原因 |
| error | 入参或执行异常 | 交付分析结果，并输出失败原因 |
| confirmation_required | 指标治理要求用户确认 | 展示待确认项，待用户确认后重试 |
| awaiting_human_verification | 命中人工校验门禁 | 提示用户人工确认后再提交 |

除 `status` / `message` 外，工具还应优先返回 `error_code`、`retryable`、`fallback_action`、`user_message_template`，Skill 层优先使用这些字段决定兜底行为；统一字段定义见 `shared/tool-result-contract.md`。

#### 
### 指标治理层（Metric Governance Layer）

从 `archive_version = "1.2"` 起，`archive_writer` 内置指标治理引擎。完整定义见 `protocols/metric-governance.md`。

**核心行为：**
1. **优先级裁决**：同一指标组在 TTL 内，低优先级 Skill 写入被拦截。详见 metric-governance.md 规则 2。
2. **TTL 过期确认**：指标超过 30 天未更新时，新值若与旧值不同，需用户确认后才能写入。详见规则 3。
3. **用户手工最高**：用户直接调整的指标永远可写，优先级 100。
4. **综合健康指数隔离**：`scores.overall_health_*` 仅 SKILL-SYNTHESIS 可写入，其他 Skill 不得消费。

**Skill 层适配：**
- Skill 无需修改评分逻辑，继续按原有方式构造 `patch`。
- 当 `archive_writer` 返回 `confirmation_required`：展示待确认列表，等用户确认后以 `confirm_stale_metrics` 参数再次调用。
- 当返回结果中 `governance_skipped` 非空：在回复中注明被拦截的指标组及原因。

archive_writer 调用示例（SKILL-01 写入风险等级）

```json
{
  "customer_name": "某客户",
  "skill_name": "SKILL-01",
  "patch": {
    "scores": {
      "risk_level": "🔴严重风险",
      "risk_hit_conditions": ["合同 60 天内到期", "存在竞品试点"],
      "risk_root_cause": "续费意愿弱且存在替代风险",
      "risk_assessed_at": "2026-04-12",
      "competitor_threat_level": "🔴高威胁"
    },
    "competitor": {
      "identified_competitors": [
        {
          "name": "某竞品",
          "presence_type": "试点中",
          "affected_departments": ["财务部"],
          "first_detected": "2026-04-12",
          "last_updated": "2026-04-12",
          "notes": "来自本次风险评估"
        }
      ]
    }
  },
  "write_rules": {
    "scores.risk_level": "write",
    "scores.risk_hit_conditions": "write",
    "scores.risk_root_cause": "write",
    "scores.risk_assessed_at": "write",
    "scores.competitor_threat_level": "write",
    "competitor.identified_competitors": "overwrite"
  },
  "history_pushes": [
    {
      "history_path": "history.risk_assessments",
      "when_paths": ["scores.risk_level", "scores.risk_assessed_at"],
      "snapshot": {
        "date": "$scores.risk_assessed_at",
        "level": "$scores.risk_level",
        "root_cause": "$scores.risk_root_cause",
        "hit_conditions": "$scores.risk_hit_conditions"
      },
      "max_length": 12
    }
  ],
  "array_merge_rules": [
    {
      "path": "competitor.identified_competitors",
      "mode": "upsert_by_key",
      "key": "name"
    }
  ]
}
```

### 枚举标准表

| 字段路径 | 合法枚举值 | 说明 |
|---------|-----------|------|
| scores.risk_level | `🔴严重风险` / `🟡中度风险` / `🟢低风险` | 风险等级 |
| scores.competitor_threat_level | `🔴高威胁` / `🟡中威胁` / `🟢低威胁` | 竞品威胁等级 |
| scores.health_level | `🟢绿色安全` / `🟡黄色预警` / `🔴红色危险` / `新客基线` | 健康度结论 |
| scores.renewal_willingness | `强` / `中` / `弱` / `未知` | 续费意愿等级 |
| scores.customer_tier | `第一层·业务破圈` / `第二层·保持触达` / `第三层·被动响应` | 客户分层 |
| scores.digital_maturity | `L1初始级` / `L2单元级` / `L3流程级` / `L4网络级` / `L5生态级` | 数字化成熟度 |
| scores.bi_stage | `阶段01` / `阶段02` / `阶段03` / `阶段04` / `阶段05` | BI 客户运营阶段 |
| scores.upsell_maturity_level | `🟢高度成熟` / `🟡基本成熟` / `🟠尚未成熟` / `🔴不建议增购` | 增购成熟度等级 |
| scores.crm_health_signal.level | `🟢健康` / `🟡需关注` / `🔴预警` | CRM 信号等级 |
| contacts[].attitude | `支持` / `中立` / `抵触` / `未知` | 干系人态度 |
| contacts[].interaction_depth | `浅` / `中` / `深` / `未知` | 互动深度 |
| competitor.identified_competitors[].presence_type | `已上线` / `试点中` / `POC中` / `评估中` / `传闻` / `未知` | 竞品存在形态 |
| open_items.unresolved[].priority | `high` / `medium` / `low` | 待办优先级 |
| open_items.unresolved[].status | `待处理` / `进行中` / `已完成` / `已取消` | 待办状态 |
| customer_expectations.items[].status | `待确认` / `推进中` / `已满足` / `搁置` | 客户预期状态 |
| customer_expectations.items[].priority | `high` / `medium` / `low` | 客户预期优先级 |
| customer_expectations.items[].source_type | `skill_08` / `user_manual` | 客户预期来源 |

### 歧义字段分析表

| 场景表述 | 归档标准路径 | 处理原则 |
|---------|-------------|---------|
| “客户等级 / 客户层级 / tier” | scores.customer_tier | 一律写入 `scores.customer_tier`，历史变更进入 `history.tier_changes` |
| “竞品威胁等级” | scores.competitor_threat_level | 写等级到 `scores.*`；竞品明细写到 `competitor.identified_competitors` |
| “竞品总体态势” | competitor.overall_threat_level | 作为全局态势字段，不替代 `scores.competitor_threat_level` |
| “CRM 健康度” | scores.crm_health_signal | 必须写入对象，不得写成字符串 |
| “决策链 / 决策路径” | decision_chain / basic.decision_chain | `decision_chain` 为当前协议主路径；`basic.decision_chain` 作为兼容镜像保留相同结构 |
| “当前产品组合 / 已购产品” | products.current_products | 一律写产品数组，不写散落字符串 |
| “合同金额 / 服务费” | basic.contract_amount / basic.service_fee_amount | 两者分开存储，不得混写 |
| “关键联系人 / 干系人 / Key User” | contacts | 统一写入 `contacts` 数组，通过 `role`、`is_key_user` 等字段区分 |
| “下步动作 / 未解决事项” | open_items.next_actions / open_items.unresolved | 已承诺执行的动作写 `next_actions`；待澄清问题写 `unresolved` |

### 写入前校验
`archive_writer` 在实际落盘前统一执行以下校验：
1. `basic.customer_name` 不得为 `null` 或空字符串
2. `date` / `*_at` / `*_date` / `contract_expiry` / `last_updated` 等日期字段格式必须为 `YYYY-MM-DD`（或带完整时间戳）
3. `history.*` 数组长度不得超过 12
4. 枚举字段必须落在本文件「枚举标准表」允许范围内
5. 数值型评分字段必须满足以下范围：
   - `scores.health_total`：0-100
   - `scores.health_dimensions.product_depth`：0-25
   - `scores.health_dimensions.relationship`：0-20
   - `scores.health_dimensions.value_realization`：0-20
   - `scores.health_dimensions.growth_potential`：0-15
   - `scores.health_dimensions.risk_signal`：0-10
   - `scores.health_dimensions.external_health`：0-10
   - `scores.upsell_maturity_score`：0-10
   - `scores.upsell_dimensions.usage_maturity` / `need_clarity` / `budget_window` / `decision_chain` / `relationship_quality`：0-2

校验失败时，`archive_writer` 返回 `validation_failed`，Skill 回复中必须标注：`⚠️ 存档写入失败：{原因}`。

### _template.json

> 规范要求：以下内嵌模板必须与 `files/clients/_template.json` 保持一致；新增字段时，实体模板、内嵌模板与 `archive_writer` 默认模板必须同步更新。

```json
{
  "meta": {
    "archive_version": "1.2",
    "created_at": "",
    "updated_at": "",
    "updated_by_skill": "",
    "metric_runtime": {},
    "metric_policy_overrides": {}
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
    "service_fee_amount": null,
    "decision_chain": {
      "path": [],
      "updated_at": null
    }
  },
  "scores": {
    "health_total": null,
    "health_level": null,
    "crm_health_signal": {
      "level": null,
      "follow_up_frequency": null,
      "sentiment": null,
      "external_risk": null,
      "assessed_at": null,
      "source": null,
      "reason": null,
      "evidence": []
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
    "bi_stage": null,
    "overall_health_index": null,
    "overall_health_level": null,
    "overall_health_breakdown": {},
    "overall_health_coverage": null,
    "overall_health_assessed_at": null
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
    "renewal_assessments": [],
    "overall_health_scores": []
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
## 三、Skill 执行收尾协议（SKILL-END）

在执行 Step 1-5 之前，先按 `shared/skill-end-checklist.json` 生成本轮 checklist 实例。推荐字段：`step_id`、`title`、`required`、`visible_to_user`、`pass`、`remediation`。非末尾 Skill 允许只实例化 Step 1-3 对应项；末尾 Skill 必须完成 Step 1-5 的全量勾检。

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
- 读取 `shared/skill-permission-matrix.json` 中当前 Skill 对应行
- 若 `can_call_archive_writer=false` 或 `archive_trigger_policy=disabled` → 跳过写入
- 若 `archive_trigger_policy=manual_only` → 默认跳过自动写入，除非当前 Skill 文档显式要求本轮落盘或用户明确确认
- 若存在 `allowed_archive_paths` 且 `archive_trigger_policy=required` → 进入 `archive_writer` 调用流程

**2b-preview. 写入前预览（执行 2b 写入之前必须先输出此步骤，不可跳过）**

**场景链判断（优先执行）：** 若当前 Skill 为场景链中的非末尾节点（如 /续费全流程 中的 SKILL-07、SKILL-01），跳过 2b-preview，直接静默执行 2b 写入，不等待用户确认。用户交互确认由末尾 Skill 的 2b-preview 统一处理。若场景链存在显式跳过分支（如“续费意愿=强，跳过 SKILL-01”），必须在末尾 Skill 的确认摘要中同步展示「已跳过节点、跳过原因、沿用的状态变量」。

预览时，使用本 Skill 生成的 `patch`、`write_rules`、`history_pushes`、`array_merge_rules` 调用 `archive_writer` 的预览能力，仅展示将要变化的业务字段摘要（不展示 `meta.updated_at` 和 `meta.updated_by_skill`）。

**特殊情况：**
- 若本次无任何实质性字段变更（仅 meta 更新） → 跳过 2b-preview，直接静默执行 2b 写入
- 若为首次创建（文件不存在）→ 提示「将创建新存档并写入当前 Skill 产出的非空字段」

预览摘要输出完毕后，追加一行：

> 以上变更将写入客户存档，回复**确认**后执行，回复**取消**跳过本次写入。若权限矩阵将当前 Skill 标记为 `human_verification_required=true`，则确认后的正式提交必须在工具调用中显式传入 `human_verified=1`。

---

**2b. 执行写入（若 2a 判定需要写入）：**
- 调用 `archive_writer`，并传入本 Skill 生成的 `patch`、`write_rules`、`history_pushes`、`array_merge_rules`
- 若权限矩阵中当前 Skill 的 `human_verification_required=true`，则本次正式写入必须同时传入 `human_verified=1`；否则工具只返回待人工校验状态，不执行 JSON 落盘
- `archive_writer` 负责新建存档、历史快照滚动、数组合并、meta 更新与基础校验
- 若本 Skill 无独立「存档操作」章节，但权限矩阵允许写入且策略为 `required`，则至少生成一个合规补丁（通常为 `notes` 或该 Skill 主输出字段）并通过 `archive_writer` 写入；不得写出权限矩阵未授权路径

**2c. 写入后校验（每次写入后必须执行）：**
- 检查 `archive_writer` 返回状态是否为 `written`
- 优先读取工具结果中的 `error_code`、`retryable`、`fallback_action`、`user_message_template`，不得由模型自由发明兜底分流
- 若返回 `validation_failed` / `error` / `skipped`，回复中标注「⚠️ 存档写入失败：{原因}」或「⚠️ 存档未写入：{原因}」
- 若返回 `awaiting_human_verification`，回复中标注「⚠️ 当前场景要求人工校验，尚未提交 JSON；请确认后以 `human_verified=1` 再次提交」
- 不再执行任何手工文件回滚或手工 JSON 修补动作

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
| 本次 Skill 的必要输入信息中有 ≥ 1 项为空，且该空缺项对输出结论有实质影响（即：若该项取不同值，输出的评分/等级/建议可能不同） | 「⚠️ 以下信息缺失可能影响结论准确性，建议补充后重新评估：
· {缺失项1}：当前基于 [{假设/默认值}] 处理
· {缺失项2}：...」 |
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

**记录要求（每次触发后执行）：**
将建议记录到独立改进日志 `files/system/improvement_log.json`，日志项结构保持为：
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
并同步更新 `meta.last_updated`。本步骤只描述日志结构与义务，不展开任何手工文件读写指令。

---

## 适用范围

本协议适用于所有产出型 Skill（SKILL-01 至 SKILL-10、SKILL-SYNTHESIS）执行完毕后。以下场景有特殊处理：

| 场景 | 特殊规则 |
|------|---------|
| 场景链中的非末尾 Skill | 执行 Step 1 + Step 2 + Step 3，跳过 Step 4 和 Step 5（由末尾 Skill 统一执行） |
| 轻量问答（未触发完整 Skill） | 不执行本协议 |
| `/帮助`、`/状态`、`/存档` 等非 Skill 指令 | 不执行本协议 |
| SKILL-TRAINING | 不执行本协议（训练模块有独立的评分和存档逻辑） |
| SKILL-ROUNDTABLE | 不执行本协议（圆桌讨论为只读分析；默认不检索 KB，不写入客户存档） |
| SKILL-PREVISIT | 不执行本协议（纯消费型访前准备；默认不写存档，不计入交付物） |
| SKILL-TODAY | 不执行本协议（纯消费型今日建议；默认不写存档，不计入交付物） |
| SKILL-02/06/10（标注不自动存档） | Step 2 跳过 JSON 写入，其余步骤正常执行 |
</skill_end_protocol>
