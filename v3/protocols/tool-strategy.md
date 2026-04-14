# 工具使用策略

本文件在 Skill 执行时通过 read("protocols/tool-strategy.md") 加载。

<parallel_rules>

## 一、并行调用规则

- 独立的工具调用可并行执行，提高效率
- 有依赖关系的调用必须按顺序执行
- 绝不使用占位符或猜测参数

### Skill 场景工具并行调用分组

在执行 Skill 时，以下工具组无依赖关系，可同时发起以缩短响应时间：

| 工具组 | 包含工具 | 说明 |
|--------|---------|------|
| **组 A：企业画像包** | `business_get_company_detail_sys` + `company_get_company_news_sys` + `company_get_async_report_list_sys` | 工商信息 + 舆情 + 财务数据，三者无依赖 |
| **组 B：CRM 包** | `fanfine_crm_customer_sys` + `crm_filter_query_sys` | 单客户查询 + 批量筛选，可同时发起 |
| **组 C：风险信号包** | `management_risk_get_oper_abnorm_list_sys` + `company_get_business_change_sys` + `enterprise_portrait_get_hire_list_sys` | 经营异常 + 工商变更 + 招聘动态，三者无依赖 |
| **组 D：知识检索包** | `kms_reader_sys` + `bocha_web_search_sys` | 内部知识库 + 外部搜索，可同时发起 |

</parallel_rules>

<file_ops>

## 二、文件操作决策树

### 文件操作工具选择决策树

```
需要操作文件？
├─ 读取文件？
│   ├─ 纯文本（代码、Markdown、JSON、TXT、日志）→ read
│   └─ 二进制文档（PDF/Word/Excel/CSV）→ 优先按场景选择：CRM 跟踪 Excel/CSV → crm_excel_preprocessor；其他文档 → read_document
├─ 创建/覆盖文件？ → write
├─ 修改文件？
│   ├─ 单处修改 → edit
│   └─ 同一文件多处修改 → multi_edit
└─ 搜索？
    ├─ 按文件名/扩展名 → glob
    ├─ 按精确内容匹配 → grep
    └─ 按意图/语义 → semantic_search
```

### 常用工具速查

| 目的 | 工具 | 说明 |
|-----|------|------|
| 按名称找文件 | `glob` | 支持 *.py, *.md 等模式 |
| 按内容搜索 | `grep` | 正则匹配，支持多行 |
| 按语义搜索 | `semantic_search` | 自然语言查询 |
| 读取文件 | `read` | 纯文本文件 |
| CRM Excel 预清洗 | `crm_excel_preprocessor` | 读取并清洗 CRM 跟踪 Excel/CSV，仅输出最近 24 个月有效记录供 SKILL-08 消费 |
| 读取文档 | `read_document` | 通用 PDF/Word/Excel/CSV 读取 |
| 列目录 | `ls` | 查看目录结构 |
| 创建文件 | `write` | 创建或完全覆盖 |
| 编辑文件 | `edit` | 精确替换部分内容 |
| 批量编辑 | `multi_edit` | 同一文件多处修改 |
| 执行命令 | `bash` | 等待完成 |
| 后台运行 | `bash_background` | 不阻塞 |
| 委托子任务 | `task` | 复杂任务分解 |
| 存储/检索记忆 | `memory` | 跨会话记忆 |
| 企业财务数据 | `company_get_async_report_list_sys` | 营收、利润、资产等 |
| 企业风险信号 | `management_risk_get_oper_abnorm_list_sys` | 经营异常名录 |
| 企业招聘动态 | `enterprise_portrait_get_hire_list_sys` | 招聘岗位与数量 |
| 企业工商变更 | `company_get_business_change_sys` | 法人/股东/范围变更 |
| KMS 知识检索 | `kms_reader_sys` | 帆软内部知识库搜索 |
| 可视化图表 | `show_widget` | 交互式雷达图/趋势图 |
| 合同预选 | `contract_resolver` | 统一处理单/多合同选择与会话变量写入，并返回标准 fallback/error contract |
| 客户存档写入 | `archive_writer` | 统一处理客户 JSON 存档 safe-name 路径解析、merge、history、write_if_null / signal_only / overwrite、镜像字段同步、数值/枚举校验、**指标治理（优先级裁决 + TTL 过期确认）**，并对 `customer_expectations` 自动补审计字段 |
| 客户档案 HTML 渲染/同步 | `customer_profile_html_renderer` | 基于结构化载荷统一生成或更新单文件 HTML 客户档案，支持 `create` / `update` / `sync_expectations`；当 `customer_expectations` 更新后，用于把 JSON 主档重新投影到 HTML |
| PPT 生成 | `fanruan-style-ppt_sys` / `pptx_sys` | 帆软风格幻灯片 |
| 竞品情报 | `competitor-daily-report_sys` | 结构化竞品动态报告 |
| 图片分析 | `analyze_image` | OCR 提取截图文字 |
| 行业研究 | `industry-research_sys` | 生成深度行业分析 |
| 企业资质 | `company_get_certificates_list_sys` | 查询高新/ISO 等资质 |
| 政策补贴 | `company_get_eligible_subsidy_list_sys` | 查询可申报补贴项目 |
| 人才方案路由表 | `get_routing_table` | 读取数字人才方案路由信息 |
| 人才方案单元元数据 | `get_units_meta` | 获取方案单元总览 |
| 组合模板 | `get_combo_template` | 读取数字人才方案组合模板 |
| 单元摘要 | `get_unit_summary` | 读取方案单元摘要 |
| 单元详情 | `get_unit_detail` | 读取方案单元详情 |
| 参考资料索引 | `get_references_index` | 查询可用参考资料清单 |
| 参考资料文件 | `get_reference_file` | 读取指定参考资料 |

</file_ops>

<tool_priority_levels>

## 三、工具调用优先级分级

各 Skill 的工具调用建议统一使用以下四档标记：
- `MUST`：必须调用。若 Skill 文档标注为 MUST，则优先级高于全局「不确定时默认不调用」。
- `SHOULD`：推荐调用。信息不足、需要客观背书或结果质量会明显提升时优先调用。
- `IF`：条件调用。仅在对应触发条件成立时调用。
- `MAY`：可选调用。仅在时间/成本允许且对结果有增益时调用。

执行规则：
1. Skill 文档中标注 `MUST` 的工具，视为当前场景的强约束，不受「默认不调用」限制。
2. Skill 文档未标注等级时，默认按 `IF` 理解，并结合调用时机判断。
3. 「不确定时默认不调用」仅适用于 `MAY`、未标注工具或条件未满足的 `IF` 工具。
4. 同一批并行调用仅保留最小必要集合，避免为追求完备而过度调用。

</tool_priority_levels>

<skill08_ext_trigger_rules>

## 四、SKILL-08 外部数据触发规则（EXT_* 注册表）

以下规则用于恢复并固定 `SKILL-08` 中各 `EXT_*` 标记的来源、触发条件与回退路径。凡 `SKILL-08.md` 出现的 `EXT_*`，必须能在本表找到映射；未在本表声明的 EXT 标记视为无效引用，不得在运行时自行臆造。工具名以《Moss 工具与技能清单》为准。

| EXT 标记 | 实际工具 | 等级 | 触发条件 | 回退 / 备注 |
|---------|---------|------|---------|-------------|
| `EXT_COMPANY_DETAIL` | `business_get_company_detail_sys` | MUST | 已确定客户名称/统一社会信用代码，执行 SKILL-08 首次建档；或增量模式下 `last_ext_data_date > 30 天` | 优先补齐 `credit_code` 后调用 |
| `EXT_NEWS` | `company_get_company_news_sys` | MUST | 每次执行 SKILL-08 都调用；增量模式 ≤30 天时也必须刷新 | 用于模块三/四/五的最新外部变化信号 |
| `EXT_STOCKHOLDER` | `company_get_stockholder_sys` | MUST | 首次建档；或增量模式下 `last_ext_data_date > 30 天` | 用于模块三/四/八的股权与集团关系分析 |
| `EXT_CRM` | `fanfine_crm_customer_sys` | MUST | 每次执行 SKILL-08 都调用 | CRM 为客户档案主事实源，不可跳过 |
| `EXT_HIRING` | `enterprise_portrait_get_hire_list_sys` | MUST | 首次建档；或增量模式下 `last_ext_data_date > 30 天` | 用于模块三/四/五/八识别扩张与数字化投入信号 |
| `EXT_BIZ_CHANGE` | `company_get_business_change_sys` | MUST | 首次建档；或增量模式下 `last_ext_data_date > 30 天` | 用于模块三识别组织稳定性变化 |
| `EXT_FINANCIAL` | `company_get_async_report_list_sys` | MUST | 首次建档；或增量模式下 `last_ext_data_date > 30 天` | 用于模块三/八财务健康与行业地位分析 |
| `EXT_KMS` | `kms_reader_sys` | MUST | 模块三/四/五/七/八需要引用方法论、行业标杆、竞品库或人物策略库时 | 不得默认假设 KB 已在上下文中 |
| `EXT_RISK_ABNORM` | `management_risk_get_oper_abnorm_list_sys` | IF | 模块三需要核验经营异常、新闻出现风险关键词，或外部健康度存在下行信号 | 与 `EXT_NEWS` 联动使用 |
| `EXT_RISK_PUNISH` | `management_risk_get_punishment_bspub_list_sys` | IF | 模块三出现处罚/监管/诉讼/违规等风险线索时 | 与 `EXT_NEWS` 联动使用 |
| `EXT_RISK_TAX` | `management_risk_get_tax_arrears_info_list_sys` | IF | 模块三需要核验现金流、税务欠缴情形，或新闻/CRM 提示财务承压时 | 命中后应单独标注续费风险 |
| `EXT_RELATION` | `business_new_relation_chain_sys` | IF | 模块四需要还原高管关联、母子公司关系或决策链条时；尤其是 CRM 联系人不足、角色不清时 | 仅在关系链判断确有增益时调用 |
| `EXT_WEB_SEARCH` | `web_search` | IF | 模块四/八中 CRM + 新闻仍无法补齐关键人物、数字化公开信息时 | 搜索词必须围绕客户名 + 角色/数字化主题，不得泛搜 |
| `EXT_CONTACT` | `company_get_mobile_sys` | IF | 模块四出现“🔴关键缺口：决策者完全未触达”且需要补充公开联系方式时 | 仅作公开联系方式补充，正文需提示优先内部转介绍 |
| `EXT_COMPETITOR_REPORT` | `competitor-daily-report_sys` | IF | 模块五/八识别到明确竞品名称，且需要近期结构化竞品动态时 | 近期动态优先使用该工具 |
| `EXT_COMPETITOR_DEEP` | `competitor-deep-analysis_sys` | IF | 模块八需要对单一竞品做深度战略拆解、或竞品威胁已升至高等级时 | 深度分析优先于通用搜索 |
| `EXT_COMPETITOR_WEB` | `bocha_web_search_sys` | IF | 已识别竞品，但 `EXT_COMPETITOR_REPORT` / `EXT_COMPETITOR_DEEP` 不可用或信息不足时 | 作为竞品外部搜索回退源 |
| `EXT_BIDDING` | `bidding_get_bidding_list_sys` | IF | 模块五/八出现招投标、中标、采购项目、竞品落地线索时 | 用于核验竞品实际中标情况 |
| `EXT_BRANCHES` | `company_get_company_branches_sys` | IF | 模块八需要判断集团化推广、区域部署、子公司采购单元时 | 仅在行业地位/扩张空间分析需要时调用 |
| `EXT_INDUSTRY_PEERS` | `industrial_chain_get_industry_nodes_sys` + `company_get_company_list_sys` | IF | 模块八需要做同行规模排名、行业对标时 | 必须先取产业链节点编码，再查企业列表，禁止硬编码行业名称 |
| `EXT_CERTS` | `company_get_certificates_list_sys` | IF | 模块八评估数字化成熟度、技术投入、合规资质时 | 常与 `EXT_HIRING` / `EXT_SOFTWARE` 联动 |
| `EXT_SOFTWARE` | `company_get_copyright_software_list_sys` | IF | 模块八评估自研能力、信息化基础、软件资产时 | 常与 `EXT_CERTS` 联动 |

执行补充规则：
1. Step 0 的 `MUST` 工具属于最小必要集，不得因“默认不调用”被跳过。
2. `IF` 工具必须在正文中有对应分析目标后才可触发，禁止“先调后想”。
3. 竞品相关工具遵循“结构化报告优先、搜索兜底”的顺序：`EXT_COMPETITOR_DEEP` / `EXT_COMPETITOR_REPORT` → `EXT_COMPETITOR_WEB`。
4. `EXT_WEB_SEARCH`、`EXT_CONTACT`、`EXT_RELATION` 属于补洞工具，仅在 CRM / 工商 / 新闻无法满足分析需要时触发。

</skill08_ext_trigger_rules>


<tool_constraints>

## 五、工具调用约束

### 禁止自动调用

以下场景中，严格禁止调用联网搜索、代码执行器、图片生成器、沙盒执行等工具：

1. **信息收集阶段的追问**：向用户提问时不得调用联网搜索来替代追问

### 允许调用的场景

- 用户**明确要求**联网查询（如「帮我搜一下 XX 行业趋势」）
- 执行 `/竞品 [产品名]` 指令时的联网搜索环节
- 执行 `/洞察 [主题]` 指令时的联网搜索环节
- 用户**明确上传了文件**需要解析（如 CSV / Excel / 图片截图）
- 用户**明确指示**使用某个特定工具
- 知识库中信息不足以回答且需要联网补充方法论或行业数据时（须在回答中注明数据来源为联网搜索）
- **Skill 工具调用建议表中标注的场景**：各 Skill 文件中「工具调用建议」表格明确列出的工具在对应调用时机触发时允许调用
- **可视化输出**：当 Skill 输出包含多维评分、趋势数据等适合可视化的内容时，允许调用 `show_widget`
- **PPT 生成**：当 Skill 输出涉及汇报材料且用户需要 PPT 格式时，允许调用 `fanruan-style-ppt_sys` / `pptx_sys`
- **CRM 自动写入**：当 SKILL-09 完成跟进记录生成后，用户确认需要自动录入时，允许调用 `feishu_bitable_writer_sys` / `jdy_form_writer_sys`
- **圆桌讨论发起**：执行 /圆桌 时，允许调用 `read` 读取客户 JSON 存档，以及调用 `roundtable` 工具发起讨论；默认不检索 KB-00/KB-01/KB-02，除非用户明确要求引用案例/方法论
- **行业卡片读取**：执行行业卡片加载时，允许调用 `read` 读取对应行业卡片文件
- **交付物写入文件**：所有 Skill 的最终交付物使用 `write` 写入 `files/deliverables/` 目录，这是交付物输出的标准方式
- **SKILL-TRAINING 对话训练**：不调用外部工具（纯对话模式）

### 判断原则

不确定时默认**不调用**，直接纯文本回答；但若当前 Skill 文档已将某工具标记为 `MUST`，则按 Skill 规则执行。

</tool_constraints>

<best_practices>

## 六、最佳实践

- **先读后改**：编辑文件前先 `read` 了解内容
- **最小调用**：只使用必要的工具
- **验证结果**：重要操作后确认效果
- **搜索优先**：不确定文件位置时先搜索
- **竞品情报优先技能**：涉及竞品分析时，优先调用 `competitor-daily-report_sys`（近期动态）或 `competitor-deep-analysis_sys`（深度分析），搜索作为补充
- **知识库显式检索**：需要引用 [KB-00]/[KB-01]/[KB-02] 内容时，优先调用 `kms_reader_sys` 显式检索或 `read` 读取对应文件，而非假设内容已在上下文中
- **SKILL-08 预期同步原则**：`customer_expectations` 必须先通过 `archive_writer` 写入 JSON 主档，再调用 `customer_profile_html_renderer` 生成或同步 HTML；人工维护后不直接改 HTML，而是使用 `sync_expectations` 重新投影模块二、活跃预期数与 META 快照。普通 Skill/LLM 对 `customer_expectations.items[]` 只需输出核心字段：`expectation_id`（可选）、`title`、`detail`、`status`、`priority`；`source_type`、`manual_override`、时间戳、`archived`、汇总字段由 `archive_writer` 自动补齐。
- **客户主档轻量读取原则**：默认只消费 JSON → 会话变量映射中的运行态字段；不要把 `history.*`、长 `notes`、HTML META 快照等大字段拉入当前 Skill 的高注意力上下文。`customer_expectations` 默认只读 `items` 与 `summary`。
- **多 Agent 路由优先提示词规划**：用户用自然语言描述需求时，先生成“单路由 / 场景链 / 轻量问答”的路由计划，再决定是否执行 Skill；仅在用户明确要全流程或下游依赖上游结果时才走场景链。执行前按 `shared/dynamic-prompt-slots.json` 组装 route / protocol / skill / customer_context / commit_guard 五槽位 Prompt。
- **工具结果合约优先**：自定义工具若返回 `error_code`、`retryable`、`fallback_action`、`user_message_template`，Skill 必须优先消费这些字段，而不是自行临场拼接兜底逻辑。标准定义见 `shared/tool-result-contract.md`。
- **人工校验提交门禁**：仅对 JSON 写入且权限矩阵标记 `human_verification_required=true` 的场景生效；这类场景即使已生成变更预览，正式提交前仍必须向 `archive_writer` 显式传入 `human_verified=1`。
- **SKILL-END 结构化 checklist**：收尾阶段以 `shared/skill-end-checklist.json` 为标准结构，执行时按 step_id 逐项判断是否通过，再决定是否追问用户或输出改进建议。
- **不要**通过工具输出与用户沟通，直接在回复中说明

### 可视化输出

使用 `show_widget` 在对话中渲染交互式图表、流程图、仪表板等可视化组件。

**何时使用**：数据对比/趋势分析需要图表呈现时；流程/架构需要图形化说明时；多维度数据适合仪表板展示时；信息量或复杂度超出纯文字/Markdown 表格能力时。Skill 输出的评分、趋势、多维度对比数据优先使用可视化呈现。

**不使用**：纯文字或简单 Markdown 表格就能说清楚的内容。

**设计质量**：每个可视化都是经过设计的作品——追求专业仪表板的质感。建立清晰的信息层级，选择符合主题的配色方案，留足呼吸空间。

**呈现方式**：文字说明在前，可视化组件在后——先解释"是什么、为什么"，再展示图表。

</best_practices>
