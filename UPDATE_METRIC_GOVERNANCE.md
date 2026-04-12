# UPDATE: Metric Governance Layer + SKILL-SYNTHESIS

**日期**: 2026-04-12
**版本升级**: archive_version 1.1 → 1.2

---

## 一、本轮变更概述

### 新增功能

1. **指标治理层（Metric Governance Layer）**
   - 为 9 个核心评分/判定指标组建立统一的优先级裁决、TTL 过期管理和写入确认机制
   - `archive_writer` 内置治理引擎，Skill 层无需修改评分逻辑

2. **SKILL-SYNTHESIS（综合健康指数评估）**
   - 全新 Skill：综合 JSON 中所有指标组，加权计算综合健康指数（0-100）
   - 路由指令：`/综合评估`
   - 🔒 产出字段（`scores.overall_health_*`）仅 SKILL-SYNTHESIS 可写入，不对其他 Skill 开放消费

---

## 二、指标组注册表（10 个指标组）

| 指标组 | 主写入 Skill | 默认优先级 | TTL |
|--------|-------------|-----------|-----|
| health_assessment | SKILL-07 | 90 | 30d |
| risk_assessment | SKILL-01 | 90 | 30d |
| upsell_assessment | SKILL-04 | 85 | 30d |
| renewal_assessment | SKILL-05 | 85 | 30d |
| competitor_threat | SKILL-01(85) / SKILL-05(80) | 85 / 80 | 30d |
| digital_maturity | SKILL-07(80) / SKILL-03(60) / SKILL-08(40) | 80 | 30d |
| bi_stage | SKILL-07(80) / SKILL-03(40) | 80 | 30d |
| customer_tier | SKILL-08 | 80 | 30d |
| crm_health_signal | SKILL-08 | 75 | 30d |
| overall_health | SKILL-SYNTHESIS | 95 | 30d |

用户手工调整：优先级 100（永远最高）

---

## 三、治理规则摘要

| 规则 | 条件 | 行为 |
|------|------|------|
| 规则 1 | 用户手工调整 | 永远放行，优先级 100 |
| 规则 2 | 未过期 + 低优先级 | 跳过写入（`governance_skipped`） |
| 规则 3 | 已过期 + 新旧值不同 | 需用户确认（`confirmation_required`） |
| 规则 4 | 已过期 + 新旧值相同 | 刷新时间戳 |
| 规则 5 | 无现有值 | 正常写入 |
| 规则 6 | history_pushes | 仅在实际写入成功时推送 |
| 规则 7 | 用户确认 | 以 `confirm_stale_metrics` 参数重调 |

---

## 四、文件变更清单

### 新增文件
| 文件 | 说明 |
|------|------|
| `v2/protocols/metric-governance.md` | 指标治理协议完整定义 |
| `v2/skills/SKILL-SYNTHESIS.md` | 综合健康指数评估 Skill |

### 修改文件
| 文件 | 变更 |
|------|------|
| `v2/tools/archive_writer/main.py` | 新增 METRIC_GROUPS 注册表、治理引擎函数（`_identify_metric_groups`、`_governance_adjudicate`、`_update_metric_runtime` 等）、`confirm_stale_metrics` 参数、`overall_health_*` 字段支持、版本升级 1.2 |
| `v2/tools/archive_writer/tool.json` | 更新描述、新增 `confirm_stale_metrics` 参数 |
| `files/clients/_template.json` | 升级至 1.2：新增 `meta.metric_runtime`、`meta.metric_policy_overrides`、`scores.overall_health_*`、`history.overall_health_scores` |
| `v2/protocols/execution-protocol.md` | 新增「指标治理层」章节 |
| `v2/protocols/tool-strategy.md` | 更新 archive_writer 工具描述 |
| `v2/system-prompt.md` | 新增 `/综合评估` 路由、NL 路由、加载 metric-governance.md |
| `v2/skills/SKILL-01.md` | 存档章节追加治理提示 |
| `v2/skills/SKILL-03.md` | 存档章节追加治理提示 |
| `v2/skills/SKILL-04.md` | 存档章节追加治理提示 |
| `v2/skills/SKILL-05.md` | 存档章节追加治理提示 |
| `v2/skills/SKILL-07.md` | 存档章节追加治理提示 + 修复 `scores.digital_maturity` 缺失 patch 项 |
| `v2/skills/SKILL-08.md` | 存档章节追加治理提示 |

---

## 五、JSON 模板新增结构

```json
{
  "meta": {
    "archive_version": "1.2",
    "metric_runtime": {},
    "metric_policy_overrides": {}
  },
  "scores": {
    "overall_health_index": null,
    "overall_health_level": null,
    "overall_health_breakdown": {},
    "overall_health_coverage": null,
    "overall_health_assessed_at": null
  },
  "history": {
    "overall_health_scores": []
  }
}
```

---

## 六、archive_writer 新增返回字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `governance_skipped` | array | 被优先级拦截的指标组 |
| `governance_pending_confirmation` | array | 需用户确认的过期指标组 |

新增状态：`confirmation_required`（当有待确认组时返回）

---

## 七、回归测试结果

```
  [OK] basic_write_with_governance
  [OK] priority_skip
  [OK] user_manual_always_writes
  [OK] stale_confirmation_required
  [OK] stale_confirmation_then_write
  [OK] overall_health_exclusive
  [OK] overall_health_synthesis_writes
  [OK] enum_validation_overall_health
  [OK] numeric_validation_overall_health
  [OK] template_v12
  [OK] same_priority_skip
  [OK] higher_priority_overwrites
  [OK] stale_same_value_refreshes
  Results: 13/13 passed ✅
```

---

## 八、顺手修复的问题

1. **SKILL-07 缺失 `scores.digital_maturity` patch 项**：execution-protocol 认为 SKILL-07 可更新 digital_maturity（优先级 80），但 SKILL-07 存档章节原先未列出此字段。本次已补齐。

---

## 九、建议后续动作

1. 在实际对话中验证治理层对多 Skill 场景链（如 /续费全流程）的行为
2. 根据线上使用反馈调整各指标组 TTL（当前统一 30 天）
3. 考虑未来将 `contacts`、`open_items` 等工作流对象纳入轻量治理
