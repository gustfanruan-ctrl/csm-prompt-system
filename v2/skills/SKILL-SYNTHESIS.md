---
> **执行前自动加载（由 system-prompt.md 入口协议完成）：**
> - protocols/execution-protocol.md（检索 + JSON 存档 + 收尾协议）
> - protocols/tool-strategy.md（工具策略 + 调用约束）
> - protocols/metric-governance.md（指标治理协议）
> - files/clients/{safe_name(客户名称)}.json（若已知客户；safe-name 规则同 archive_writer）
---

# [SKILL-SYNTHESIS] 客户综合健康指数评估

## 定位说明

本 Skill 是独立的「综合评估层」，**不替代任何单项评分 Skill**（如 SKILL-07 健康度、SKILL-01 风险等）。

核心职责：读取客户 JSON 存档中已有的各项指标组结果，按静态规则加权计算综合健康指数（Overall Health Index, OHI），为 CSM 提供「一眼看全局」的决策辅助视图。

**🔒 消费限制：本 Skill 的产出（`scores.overall_health_*`）不对其他 Skill 开放消费。其他 Skill 不得读取、引用或展示综合健康指数相关字段。此设计目的是防止综合指数反向影响各单项评分 Skill 的独立判断。**

## 触发条件
- 用户输入 `/综合评估`
- 自然语言匹配：「综合评估」「整体健康度」「全景评分」「overall health」

## 前置条件
- 必须已有客户 JSON 存档文件
- 存档中至少有 **2 个** 核心指标组已填充，否则提示：「⚠️ 当前存档中已评估的指标不足，建议先执行对应场景积累数据后再做综合评估。」

## 信息来源

本 Skill **不做任何新的信息收集和工具调用**（除 `archive_writer` 外），完全基于存档中已有指标组的最新值进行计算。

读取以下指标组（从 `files/clients/{safe_name(客户名称)}.json` 中获取）：

| 指标组 | 主要读取字段 | 权重 |
|--------|------------|------|
| health_assessment | `scores.health_total` | 30% |
| risk_assessment | `scores.risk_level` | 20% |
| renewal_assessment | `scores.renewal_willingness` | 15% |
| upsell_assessment | `scores.upsell_maturity_score` | 10% |
| customer_tier | `scores.customer_tier` | 10% |
| competitor_threat | `scores.competitor_threat_level` | 10% |
| digital_stage | `scores.digital_maturity` + `scores.bi_stage` | 5% |

## 刚性评分规则（模型必须严格按此计算，禁止自由裁量）

### Step 1：原始值 → 百分制转换

每个指标组先转换为 0-100 分。

**health_assessment（权重 30%）：**

| 条件 | 转换分 |
|------|-------|
| `scores.health_total` 有值（0-100） | 直接取值 |
| `scores.health_total` 为 null | 该组不参与计算，权重重分配 |

**risk_assessment（权重 20%）：**

| `scores.risk_level` 值 | 转换分 |
|------------------------|-------|
| 🟢低风险 | 90 |
| 🟡中度风险 | 50 |
| 🔴严重风险 | 10 |
| null | 该组不参与计算 |

**renewal_assessment（权重 15%）：**

| `scores.renewal_willingness` 值 | 转换分 |
|--------------------------------|-------|
| 强 | 90 |
| 中 | 60 |
| 弱 | 20 |
| 未知 | 50 |
| null | 该组不参与计算 |

**upsell_assessment（权重 10%）：**

| 条件 | 转换分 |
|------|-------|
| `scores.upsell_maturity_score` 有值（0-10） | `值 × 10` |
| null | 该组不参与计算 |

**customer_tier（权重 10%）：**

| `scores.customer_tier` 值 | 转换分 |
|--------------------------|-------|
| 第一层·业务破圈 | 90 |
| 第二层·保持触达 | 60 |
| 第三层·被动响应 | 30 |
| null | 该组不参与计算 |

**competitor_threat（权重 10%）：**

| `scores.competitor_threat_level` 值 | 转换分 |
|------------------------------------|-------|
| 🟢低威胁 | 90 |
| 🟡中威胁 | 50 |
| 🔴高威胁 | 10 |
| null | 该组不参与计算 |

**digital_stage（权重 5%）：**

取 `scores.digital_maturity` 和 `scores.bi_stage` 的平均值。

| `scores.digital_maturity` 值 | 转换分 |
|-----------------------------|-------|
| L5生态级 | 100 |
| L4网络级 | 80 |
| L3流程级 | 60 |
| L2单元级 | 40 |
| L1初始级 | 20 |
| null | 仅用 bi_stage |

| `scores.bi_stage` 值 | 转换分 |
|---------------------|-------|
| 阶段05 | 100 |
| 阶段04 | 80 |
| 阶段03 | 60 |
| 阶段02 | 40 |
| 阶段01 | 20 |
| null | 仅用 digital_maturity |

- 两者都有值：取平均
- 仅一个有值：取该值
- 两者都为 null：该组不参与计算

### Step 2：权重重分配

若某指标组为 null（不参与计算），其权重按比例分配到其余有效组。

公式：`有效组新权重 = 原始权重 / (1 - 缺失组权重总和)`

### Step 3：加权计算

`overall_health_index = Σ (有效组转换分 × 有效组新权重)`

四舍五入取整。

### Step 4：等级判定

| 分数区间 | 等级 |
|---------|------|
| 80-100 | 🟢综合健康 |
| 50-79 | 🟡综合关注 |
| 0-49 | 🔴综合预警 |

### Step 5：覆盖度评估

`overall_health_coverage` = 有效指标组数量 / 7（总指标组数）

| 覆盖率 | 标签 |
|--------|------|
| ≥ 6/7 (≥ 85%) | 📊 高覆盖 |
| 4-5/7 (57%-71%) | 📊 中覆盖 |
| 2-3/7 (28%-42%) | ⚠️ 低覆盖（评分参考性有限） |

### 综合击穿规则

以下条件优先于加权计算结果：

1. 若 `scores.risk_level` = 🔴严重风险 **且** `scores.health_total` < 30 → 综合等级强制为 🔴综合预警，无论总分多少
2. 若有效指标组 < 3 个 → 综合等级标记为「⚠️ 数据不足，仅供参考」，不使用 🟢/🟡/🔴 标签

## 输出格式

### 综合健康指数卡

```
┌──────────────────────────────────────────┐
│  综合健康指数（Overall Health Index）     │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  🟢/🟡/🔴  [XX] 分   覆盖度 [X/7]        │
│  评估时间：YYYY-MM-DD                      │
└──────────────────────────────────────────┘
```

### 分项明细表（每次必须输出）

| 指标组 | 来源 Skill | 原始值 | 转换分 | 权重 | 加权分 | 最后更新 | 状态 |
|--------|-----------|--------|--------|------|--------|---------|------|
| 健康度 | SKILL-07 | 72分 | 72 | 33.3% | 24.0 | 2026-04-01 | ⏰ 即将过期 |
| 风险等级 | SKILL-01 | 🟡中度风险 | 50 | 22.2% | 11.1 | 2026-03-28 | ✅ 有效 |
| ... | ... | ... | ... | ... | ... | ... | ... |
| **综合** | | | | **100%** | **[XX]** | | |

状态标记规则：
- ✅ 有效：距最后更新 ≤ 20 天
- ⏰ 即将过期：距最后更新 21-30 天
- ❌ 已过期：距最后更新 > 30 天
- ➖ 缺失：无数据

### 核心发现总结

输出 3-5 条核心发现，结构：
1. 综合结论（一句话）
2. 最强维度及原因
3. 最弱维度及原因
4. 数据缺口建议（缺失的指标组应执行哪个场景来补齐）
5. 趋势判断（若有历史数据）

### 可视化

使用 `show_widget` 生成：
1. **综合仪表盘**：七个指标组的转换分雷达图
2. **趋势图**：若 `history.overall_health_scores` 有 ≥ 2 条记录，生成趋势折线图

## 存档操作

评估完成后，统一调用 `archive_writer` 写入。

**建议调用载荷：**
- `customer_name` = 客户名称
- `skill_name` = "SKILL-SYNTHESIS"
- `history_pushes`：当旧 `scores.overall_health_index` 非空时，将 `{date, index, level, coverage, breakdown}` 压入 `history.overall_health_scores`，最大保留 12 条
- `patch`：
  - `scores.overall_health_index`
  - `scores.overall_health_level`
  - `scores.overall_health_breakdown`（各指标组的转换分和权重明细）
  - `scores.overall_health_coverage`（如 "5/7"）
  - `scores.overall_health_assessed_at`

**执行约束：**
1. `archive_writer` 负责：读取/创建文件、history 滚动、`meta` 更新、基础校验。
2. `archive_writer` 通过指标组注册表校验：只有 `skill_name = "SKILL-SYNTHESIS"` 才能写入 `overall_health` 组。
3. 若工具返回失败，仍要正常输出评估结果，但标注「⚠️ 存档写入失败」。
4. 写入成功后，读取 `history.overall_health_scores` 用于趋势对比。

## 工具调用建议

| 执行环节 | 建议工具 | 调用目的 | 调用时机 |
|---------|---------|---------|---------|
| **存档读取** | `read` | 读取客户 JSON 存档获取各指标组数据 | 评估开始前（**必须执行**） |
| **评估存档** | `archive_writer` | 写入综合健康指数 | 评估完成后（**必须执行**） |
| **可视化** | `show_widget` | 生成雷达图和趋势图 | 评估完成后（**必须执行**） |

> 本 Skill 不调用任何外部数据工具。所有输入均来自客户 JSON 存档。

## 注意事项

- **定位明确**：本 Skill 是「汇总视图」，不做深入分析或行动建议。深入分析请转到对应单项 Skill。
- **数据依赖**：综合指数的质量完全取决于各单项指标的更新频率。如覆盖度低于 4/7，在输出中强调此限制。
- **不产生连锁触发**：本 Skill 的输出不应触发其他 Skill 的自动执行。
- **过期指标标注**：评估时应标注各指标的过期状态，帮助 CSM 判断哪些指标需要刷新。
- **与 SKILL-07 的区别**：SKILL-07 聚焦健康度六维详细评分（需要信息收集和外部工具）；本 Skill 仅做已有数据的加权汇总（零工具调用、零信息收集）。
