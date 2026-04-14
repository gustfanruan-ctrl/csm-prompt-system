# 客户指标治理协议（Metric Governance Protocol）

> 本协议定义「客户 JSON 存档」中核心评分/判定指标的**输入口径、注入优先级、过期策略和写入裁决规则**。
> 所有写入指标的 Skill 和 `archive_writer` 工具必须遵守本协议。
> 本协议从 `archive_version = "1.2"` 开始生效。

---

## 一、核心概念

### 指标组（Metric Group）
- 一组在业务上必须**整体写入、整体保护**的 JSON 字段。
- 例如 `health_assessment` 包含 `scores.health_total`、`scores.health_level`、`scores.health_dimensions.*` 等全部健康度字段。
- 治理判断以指标组为粒度执行，不在单字段层面做优先级裁决，防止同一组内字段版本错位。

### 优先级（Priority）
- 数值型（0-100），数字越大优先级越高。
- 同一指标组在未过期时，低优先级 Skill 不得覆盖高优先级结果。
- 用户手工调整永远为最高优先级 100。

### TTL（Time To Live）
- 指标组写入后的有效期（天数），默认 30 天。
- 过期判断基于 `meta.metric_runtime.{group}.last_written_at`。
- 过期后新值若与旧值不同，不直接覆盖，而是触发用户确认。

### 来源类型（Source Type）
| 来源类型 | 说明 |
|---------|------|
| `skill` | 由 Skill 执行产出 |
| `user_manual` | 用户直接告知或通过 /状态 手工修改 |

---

## 二、指标组注册表

### 1. health_assessment — 客户健康度

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.health_total`, `scores.health_level`, `scores.health_dimensions.product_depth`, `scores.health_dimensions.relationship`, `scores.health_dimensions.value_realization`, `scores.health_dimensions.growth_potential`, `scores.health_dimensions.risk_signal`, `scores.health_dimensions.external_health`, `scores.health_击穿触发`, `scores.health_scored_at` |
| **注入 Skill** | SKILL-07（主写入） |
| **计算口径** | 六维加权评分（25+20+20+15+10+10=100），含新客基线模式和单项击穿规则 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-07: 90, user_manual: 100 |
| **历史路径** | `history.health_scores`（最大 12 条） |

### 2. risk_assessment — 风险等级

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.risk_level`, `scores.risk_hit_conditions`, `scores.risk_root_cause`, `scores.risk_assessed_at` |
| **注入 Skill** | SKILL-01（主写入） |
| **计算口径** | 8 条严重条件 + 9 条中度条件，命中最高即判定；≥3 中度自动升严重 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-01: 90, user_manual: 100 |
| **历史路径** | `history.risk_assessments`（最大 12 条） |

### 3. upsell_assessment — 增购成熟度

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.upsell_maturity_score`, `scores.upsell_maturity_level`, `scores.upsell_dimensions.usage_maturity`, `scores.upsell_dimensions.need_clarity`, `scores.upsell_dimensions.budget_window`, `scores.upsell_dimensions.decision_chain`, `scores.upsell_dimensions.relationship_quality`, `scores.upsell_assessed_at` |
| **注入 Skill** | SKILL-04（主写入） |
| **计算口径** | 五维各 0-2 分，总分 0-10，映射为四档成熟度等级 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-04: 85, user_manual: 100 |
| **历史路径** | `history.upsell_assessments`（最大 12 条） |

### 4. renewal_assessment — 续费评估

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.renewal_willingness`, `scores.renewal_start_date`, `scores.renewal_assessed_at` |
| **注入 Skill** | SKILL-05（主写入），用户直接提供 |
| **计算口径** | 续费意愿四档（强/中/弱/未知），可从健康度、竞品、主动表态推断；启动天数由意愿×金额矩阵确定 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-05: 85, user_manual: 100 |
| **历史路径** | `history.renewal_assessments`（最大 12 条） |

### 5. competitor_threat — 竞品威胁

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.competitor_threat_level` |
| **注入 Skill** | SKILL-01, SKILL-05 |
| **计算口径** | 全局三档（🔴高威胁 / 🟡中威胁 / 🟢低威胁），SKILL-01 和 SKILL-05 共用同一判定标准 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-01: 85, SKILL-05: 80, user_manual: 100 |
| **历史路径** | 无独立历史（跟随 risk / renewal 快照） |

### 6. digital_maturity — 数字化成熟度

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.digital_maturity` |
| **注入 Skill** | SKILL-03（初始写入）, SKILL-07（更新）, SKILL-08（补空） |
| **计算口径** | GB/T 43439 五级模型（L1-L5），SKILL-03 有完整 5 条×5 级判定表 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-07: 80, SKILL-03: 60, SKILL-08: 40, user_manual: 100 |
| **历史路径** | 无独立历史 |

### 7. bi_stage — BI 运营阶段

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.bi_stage` |
| **注入 Skill** | SKILL-07（主写入）, SKILL-03（write_if_null） |
| **计算口径** | 五阶段制（阶段01 ~ 阶段05），按产品使用深度退出标准判定 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-07: 80, SKILL-03: 40, user_manual: 100 |
| **历史路径** | 无独立历史 |

### 8. customer_tier — 客户分层

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.customer_tier`, `scores.tier_assessed_at` |
| **注入 Skill** | SKILL-08（主写入） |
| **计算口径** | 三层制，从第一层开始逐层检查必要条件，首次命中即停止 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-08: 80, user_manual: 100 |
| **历史路径** | `history.tier_changes`（最大 12 条） |

### 9. crm_health_signal — CRM 健康信号

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.crm_health_signal.*` |
| **注入 Skill** | SKILL-08（signal_only） |
| **计算口径** | 结构化信号包，非最终判定；SKILL-07 消费时有 ≤90 天有效窗口 |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-08: 75, user_manual: 100 |
| **历史路径** | 无独立历史 |

### 10. overall_health — 客户综合健康指数

| 项 | 值 |
|----|-----|
| **涉及字段** | `scores.overall_health_index`, `scores.overall_health_level`, `scores.overall_health_breakdown`, `scores.overall_health_coverage`, `scores.overall_health_assessed_at` |
| **注入 Skill** | SKILL-SYNTHESIS（唯一写入源） |
| **计算口径** | 加权综合全部指标组，详见 SKILL-SYNTHESIS.md |
| **默认 TTL** | 30 天 |
| **来源优先级** | SKILL-SYNTHESIS: 95, user_manual: 100 |
| **历史路径** | `history.overall_health_scores`（最大 12 条） |
| **消费限制** | 🔒 **不对其他 Skill 开放消费**；其他 Skill 不得读取或引用本指标组字段 |

---

## 三、写入裁决规则

`archive_writer` 在执行 `_merge_patch` 之前，对本次 `patch` 触及的每个指标组执行以下裁决流程。

### 规则 1：用户手工调整永远放行
- 若 `skill_name` 以 `USER_` 开头或为 `user_manual` → 直接写入
- `source_type = "user_manual"`, `priority = 100`
- 写入后更新 `metric_runtime` 并标记 `manual_override = true`

### 规则 2：未过期 + 低优先级 → 跳过
条件：
- 当前指标组在 `metric_runtime` 中有记录
- `last_written_at` + `ttl_days` > 今天
- 新来源优先级 **≤** 当前优先级（且当前非空）

结果：
- 该指标组整体从 patch 中剔除
- 记录到返回值 `governance_skipped` 列表
- 返回状态中包含 `skipped_by_priority` 信息

### 规则 3：已过期 + 新旧值不同 → 需确认
条件：
- 当前指标组在 `metric_runtime` 中有记录
- `last_written_at` + `ttl_days` ≤ 今天
- 新值与旧值不完全相同

结果：
- 该指标组暂不写入
- 记录到返回值 `governance_pending_confirmation` 列表
- 整体状态变为 `confirmation_required`（若有任何待确认组）
- Skill 层应询问用户："该指标已超过 {ttl_days} 天未更新，本次新结果与旧值不同，是否写入？"

### 规则 4：已过期 + 新旧值相同 → 刷新时间
- 仅更新 `metric_runtime.last_written_at` 和 `expires_at`
- 不推历史
- 返回 `written`

### 规则 5：无现有值 → 正常写入
- 首次写入，无需优先级和 TTL 判断
- 正常 merge → 推历史 → 更新 metric_runtime

### 规则 6：history_pushes 跟随写入结果
- 被优先级拦截 → 不推 history
- 待确认 → 不推 history
- 用户确认后才真正写入 → 此时推 history

### 规则 7：用户确认写入
当用户确认后，Skill 再次调用 `archive_writer`，传入 `confirm_stale_metrics = ["指标组名"]`。此时：
- 跳过优先级和 TTL 判断
- 直接执行 merge + history_pushes
- 更新 metric_runtime

---

## 四、JSON 存储结构

### meta.metric_runtime
```json
{
  "meta": {
    "metric_runtime": {
      "health_assessment": {
        "source": "SKILL-07",
        "source_type": "skill",
        "priority": 90,
        "last_written_at": "2026-04-12",
        "expires_at": "2026-05-12",
        "manual_override": false
      }
    }
  }
}
```

### meta.metric_policy_overrides（可选）
客户级别的治理策略覆盖。当需要为某个客户自定义 TTL 或优先级时写入。
```json
{
  "meta": {
    "metric_policy_overrides": {
      "digital_maturity": {
        "ttl_days": 60,
        "source_priorities": {
          "SKILL-03": 80
        }
      }
    }
  }
}
```
`archive_writer` 在读取优先级和 TTL 时：`metric_policy_overrides` 中的值 > 本协议默认值。

---

## 五、不纳入治理的字段

以下字段属于「事实记录 / 工作流对象」，不纳入指标组治理，继续使用原有 `write_rules` 逻辑：

- `basic.*`（客户基础信息）
- `contacts`（联系人列表）
- `products.*`（产品使用信息）
- `competitor.identified_competitors`（竞品明细）
- `competitor.overall_threat_level`（竞品综合态势）
- `decision_chain`
- `open_items.*`
- `notes`

---

## 六、archive_writer 新增返回字段

在原有返回结构基础上，新增：

| 字段 | 类型 | 说明 |
|------|------|------|
| `governance_skipped` | array | 被优先级拦截的指标组列表，每项含 `{group, reason, current_source, current_priority, incoming_priority}` |
| `governance_pending_confirmation` | array | 需用户确认的指标组列表，每项含 `{group, reason, current_value_summary, new_value_summary, stale_days}` |

当 `governance_pending_confirmation` 非空时，`status = "confirmation_required"`。

---

## 七、Skill 层行为变更

Skill 层不需要修改其评分/判定逻辑，只需在「存档操作」中适配以下行为：

1. 继续按原有方式构造 `patch`、`write_rules`、`history_pushes`、`array_merge_rules`。
2. 当 `archive_writer` 返回 `skipped_by_priority`（在 `governance_skipped` 中体现）：
   - 正文保留分析结果
   - 追加提示：「ℹ️ {指标组名} 未写入存档：已有更高优先级的评估结果且未过期。」
3. 当 `archive_writer` 返回 `confirmation_required`：
   - 正文保留分析结果
   - 向用户展示待确认列表，询问是否写入
   - 用户确认后，以 `confirm_stale_metrics` 参数再次调用 `archive_writer`
4. 当 `archive_writer` 返回 `written` 且 `governance_skipped` 为空：正常继续。

---

## 八、综合健康指数消费限制

`scores.overall_health_index` 及其伴随字段（`overall_health_level`, `overall_health_breakdown`, `overall_health_coverage`, `overall_health_assessed_at`）：

1. **仅 SKILL-SYNTHESIS 可写入**，`archive_writer` 通过指标组注册表强制校验。
2. **不对其他 Skill 开放消费**：其他 Skill 执行时不得读取、引用、展示此字段。
3. 不纳入 `core/main-system.md` 的会话变量对照表。
4. 仅在 `/综合评估` 斜杠指令或 SKILL-SYNTHESIS 自身输出中展示。

此设计目的：综合指数是"决策辅助"定位，不应反向影响各单项评分 Skill 的独立判断。
