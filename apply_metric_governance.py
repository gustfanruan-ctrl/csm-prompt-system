#!/usr/bin/env python3
"""
Apply Metric Governance Layer + SKILL-SYNTHESIS changes.
Run from repo root: python3 apply_metric_governance.py
"""
import json, re, textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ──────────────────────────────────────────────────────────────
# 1. UPDATE archive_writer/main.py
# ──────────────────────────────────────────────────────────────
aw_path = ROOT / "v2" / "tools" / "archive_writer" / "main.py"
aw = aw_path.read_text("utf-8")

# 1a. Add METRIC_GROUPS registry + helpers AFTER NUMERIC_RANGES block
METRIC_GROUPS_BLOCK = '''

# ─── Metric Governance Registry ─────────────────────────────
METRIC_GROUPS: Dict[str, Dict[str, Any]] = {
    "health_assessment": {
        "fields": [
            "scores.health_total", "scores.health_level",
            "scores.health_dimensions.product_depth", "scores.health_dimensions.relationship",
            "scores.health_dimensions.value_realization", "scores.health_dimensions.growth_potential",
            "scores.health_dimensions.risk_signal", "scores.health_dimensions.external_health",
            "scores.health_击穿触发", "scores.health_scored_at",
        ],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-07": 90, "user_manual": 100},
    },
    "risk_assessment": {
        "fields": [
            "scores.risk_level", "scores.risk_hit_conditions",
            "scores.risk_root_cause", "scores.risk_assessed_at",
        ],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-01": 90, "user_manual": 100},
    },
    "upsell_assessment": {
        "fields": [
            "scores.upsell_maturity_score", "scores.upsell_maturity_level",
            "scores.upsell_dimensions.usage_maturity", "scores.upsell_dimensions.need_clarity",
            "scores.upsell_dimensions.budget_window", "scores.upsell_dimensions.decision_chain",
            "scores.upsell_dimensions.relationship_quality", "scores.upsell_assessed_at",
        ],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-04": 85, "user_manual": 100},
    },
    "renewal_assessment": {
        "fields": [
            "scores.renewal_willingness", "scores.renewal_start_date",
            "scores.renewal_assessed_at",
        ],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-05": 85, "user_manual": 100},
    },
    "competitor_threat": {
        "fields": ["scores.competitor_threat_level"],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-01": 85, "SKILL-05": 80, "user_manual": 100},
    },
    "digital_maturity": {
        "fields": ["scores.digital_maturity"],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-07": 80, "SKILL-03": 60, "SKILL-08": 40, "user_manual": 100},
    },
    "bi_stage": {
        "fields": ["scores.bi_stage"],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-07": 80, "SKILL-03": 40, "user_manual": 100},
    },
    "customer_tier": {
        "fields": ["scores.customer_tier", "scores.tier_assessed_at"],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-08": 80, "user_manual": 100},
    },
    "crm_health_signal": {
        "fields": [
            "scores.crm_health_signal.level", "scores.crm_health_signal.follow_up_frequency",
            "scores.crm_health_signal.sentiment", "scores.crm_health_signal.external_risk",
            "scores.crm_health_signal.assessed_at", "scores.crm_health_signal.source",
            "scores.crm_health_signal.reason", "scores.crm_health_signal.evidence",
        ],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-08": 75, "user_manual": 100},
    },
    "overall_health": {
        "fields": [
            "scores.overall_health_index", "scores.overall_health_level",
            "scores.overall_health_breakdown", "scores.overall_health_coverage",
            "scores.overall_health_assessed_at",
        ],
        "default_ttl_days": 30,
        "source_priorities": {"SKILL-SYNTHESIS": 95, "user_manual": 100},
    },
}


def _identify_metric_groups(patch: Dict[str, Any], prefix: str = "") -> set:
    """Return set of metric group names touched by this patch."""
    touched: set = set()
    for key, val in (patch or {}).items():
        path = f"{prefix}.{key}" if prefix else key
        for group_name, group_def in METRIC_GROUPS.items():
            for field_pattern in group_def["fields"]:
                if field_pattern.endswith(".*"):
                    base = field_pattern[:-2]
                    if path == base or path.startswith(base + "."):
                        touched.add(group_name)
                elif path == field_pattern or field_pattern.startswith(path + "."):
                    touched.add(group_name)
                elif path.startswith(field_pattern + "."):
                    touched.add(group_name)
        if isinstance(val, dict):
            touched |= _identify_metric_groups(val, path)
    return touched


def _get_metric_priority(group_name: str, skill_name: str, archive: Dict[str, Any]) -> int:
    """Get priority for a skill writing to a metric group, considering overrides."""
    group_def = METRIC_GROUPS.get(group_name, {})
    priorities = dict(group_def.get("source_priorities", {}))
    overrides = _get_in(archive, f"meta.metric_policy_overrides.{group_name}.source_priorities")
    if isinstance(overrides, dict):
        priorities.update(overrides)
    if skill_name.startswith("USER_") or skill_name == "user_manual":
        return 100
    return priorities.get(skill_name, 0)


def _get_metric_ttl(group_name: str, archive: Dict[str, Any]) -> int:
    """Get TTL days for a metric group, considering overrides."""
    group_def = METRIC_GROUPS.get(group_name, {})
    default_ttl = group_def.get("default_ttl_days", 30)
    override = _get_in(archive, f"meta.metric_policy_overrides.{group_name}.ttl_days")
    if isinstance(override, (int, float)) and override > 0:
        return int(override)
    return default_ttl


def _is_metric_expired(group_name: str, archive: Dict[str, Any], today: str) -> bool:
    """Check if a metric group has expired."""
    runtime = _get_in(archive, f"meta.metric_runtime.{group_name}")
    if not isinstance(runtime, dict):
        return False  # no record → not expired (treat as first write)
    expires_at = runtime.get("expires_at", "")
    if not expires_at:
        return True
    return today > expires_at


def _metric_has_existing_value(group_name: str, archive: Dict[str, Any]) -> bool:
    """Check if any field in the metric group has a non-empty value."""
    group_def = METRIC_GROUPS.get(group_name, {})
    for field_pattern in group_def.get("fields", []):
        if field_pattern.endswith(".*"):
            base = field_pattern[:-2]
            container = _get_in(archive, base)
            if isinstance(container, dict):
                for v in container.values():
                    if not _is_empty(v):
                        return True
        else:
            val = _get_in(archive, field_pattern)
            if not _is_empty(val):
                return True
    return False


def _extract_group_values(group_name: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract field values belonging to a metric group from an archive/patch."""
    group_def = METRIC_GROUPS.get(group_name, {})
    result = {}
    for field_pattern in group_def.get("fields", []):
        if field_pattern.endswith(".*"):
            base = field_pattern[:-2]
            val = _get_in(data, base)
            if val is not None:
                result[base] = copy.deepcopy(val)
        else:
            val = _get_in(data, field_pattern)
            if val is not None:
                result[field_pattern] = copy.deepcopy(val)
    return result


def _remove_group_from_patch(patch: Dict[str, Any], group_name: str) -> Dict[str, Any]:
    """Return a deep copy of patch with all fields of the specified group removed."""
    group_def = METRIC_GROUPS.get(group_name, {})
    field_prefixes = set()
    for f in group_def.get("fields", []):
        if f.endswith(".*"):
            field_prefixes.add(f[:-2])
        else:
            field_prefixes.add(f)

    def _clean(obj, prefix):
        if not isinstance(obj, dict):
            return obj
        result = {}
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            remove = False
            for fp in field_prefixes:
                if path == fp or path.startswith(fp + ".") or fp.startswith(path + "."):
                    remove = True
                    break
            if remove:
                continue
            if isinstance(v, dict):
                cleaned = _clean(v, path)
                if cleaned:
                    result[k] = cleaned
            else:
                result[k] = v
        return result

    return _clean(copy.deepcopy(patch), "")


def _update_metric_runtime(archive: Dict[str, Any], group_name: str, skill_name: str,
                           priority: int, today: str, ttl_days: int, manual: bool,
                           changed: List[str]) -> None:
    """Update metric_runtime entry for a group after successful write."""
    from datetime import datetime as _dt, timedelta as _td
    try:
        expires = (_dt.strptime(today, "%Y-%m-%d") + _td(days=ttl_days)).strftime("%Y-%m-%d")
    except Exception:
        expires = today
    runtime_path = f"meta.metric_runtime.{group_name}"
    entry = {
        "source": skill_name,
        "source_type": "user_manual" if manual else "skill",
        "priority": priority,
        "last_written_at": today,
        "expires_at": expires,
        "manual_override": manual,
    }
    _set_in(archive, runtime_path, entry)
    if runtime_path not in changed:
        changed.append(runtime_path)


def _governance_adjudicate(archive: Dict[str, Any], patch: Dict[str, Any],
                           skill_name: str, today: str,
                           confirm_stale_metrics: Optional[List[str]] = None
                           ) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Adjudicate metric governance for all groups in the patch.
    Returns: (filtered_patch, governance_skipped, governance_pending_confirmation)
    """
    touched_groups = _identify_metric_groups(patch)
    skipped: List[Dict[str, Any]] = []
    pending: List[Dict[str, Any]] = []
    is_user = skill_name.startswith("USER_") or skill_name == "user_manual"
    confirmed = set(confirm_stale_metrics or [])
    filtered_patch = copy.deepcopy(patch)

    for group_name in touched_groups:
        group_def = METRIC_GROUPS.get(group_name)
        if not group_def:
            continue

        # Exclusive-source check: overall_health only writable by SKILL-SYNTHESIS
        if group_name == "overall_health" and skill_name != "SKILL-SYNTHESIS" and not is_user:
            filtered_patch = _remove_group_from_patch(filtered_patch, group_name)
            skipped.append({
                "group": group_name,
                "reason": f"仅 SKILL-SYNTHESIS 可写入 {group_name}",
                "current_source": None,
                "current_priority": None,
                "incoming_priority": 0,
            })
            continue

        incoming_priority = _get_metric_priority(group_name, skill_name, archive)
        has_existing = _metric_has_existing_value(group_name, archive)
        runtime = _get_in(archive, f"meta.metric_runtime.{group_name}")
        current_priority = runtime.get("priority", 0) if isinstance(runtime, dict) else 0
        current_source = runtime.get("source", "") if isinstance(runtime, dict) else ""

        # User always wins
        if is_user:
            continue

        # Confirmed stale → skip governance
        if group_name in confirmed:
            continue

        # No existing value → allow
        if not has_existing:
            continue

        expired = _is_metric_expired(group_name, archive, today)

        if not expired:
            # Rule 2: not expired, low priority → skip
            if incoming_priority <= current_priority and current_priority > 0:
                filtered_patch = _remove_group_from_patch(filtered_patch, group_name)
                skipped.append({
                    "group": group_name,
                    "reason": f"未过期，当前优先级({current_source}:{current_priority}) ≥ 新优先级({skill_name}:{incoming_priority})",
                    "current_source": current_source,
                    "current_priority": current_priority,
                    "incoming_priority": incoming_priority,
                })
                continue
        else:
            # Rule 3: expired, different value → confirmation needed
            old_vals = _extract_group_values(group_name, archive)
            new_vals = _extract_group_values(group_name, patch)
            if old_vals != new_vals:
                filtered_patch = _remove_group_from_patch(filtered_patch, group_name)
                ttl_days = _get_metric_ttl(group_name, archive)
                last_written = runtime.get("last_written_at", "未知") if isinstance(runtime, dict) else "未知"
                stale_days = 0
                try:
                    from datetime import datetime as _dt
                    stale_days = (_dt.strptime(today, "%Y-%m-%d") - _dt.strptime(last_written, "%Y-%m-%d")).days
                except Exception:
                    pass
                pending.append({
                    "group": group_name,
                    "reason": f"指标已过期({stale_days}天未更新)，新旧值不同",
                    "current_value_summary": str(old_vals)[:200],
                    "new_value_summary": str(new_vals)[:200],
                    "stale_days": stale_days,
                })
                continue
            # Rule 4: expired, same value → just refresh time (patch stays, runtime updated later)

    return filtered_patch, skipped, pending

'''

# Insert METRIC_GROUPS_BLOCK after NUMERIC_RANGES
assert "NUMERIC_RANGES" in aw, "Cannot find NUMERIC_RANGES"
# Find the closing brace of NUMERIC_RANGES
nr_start = aw.index("NUMERIC_RANGES")
# Find the next line that starts with } at column 0 after NUMERIC_RANGES
search_from = aw.index("}", nr_start)
while aw[search_from-1] != '\n' and search_from < len(aw)-1:
    search_from = aw.index("}", search_from+1)
insert_pos = search_from + 1  # after the }
# Check there's a newline
if aw[insert_pos:insert_pos+1] == '\n':
    insert_pos += 1
aw = aw[:insert_pos] + METRIC_GROUPS_BLOCK + aw[insert_pos:]

# 1b. Add overall_health fields to DEFAULT_TEMPLATE scores section
template_insert = '''        "overall_health_index": null,
        "overall_health_level": null,
        "overall_health_breakdown": {},
        "overall_health_coverage": null,
        "overall_health_assessed_at": null,'''

# Insert before the closing of scores block (before "bi_stage": null + next line closing })
aw = aw.replace(
    '        "bi_stage": None,\n    },\n    "contacts"',
    '        "bi_stage": None,\n'
    '        "overall_health_index": None,\n'
    '        "overall_health_level": None,\n'
    '        "overall_health_breakdown": {},\n'
    '        "overall_health_coverage": None,\n'
    '        "overall_health_assessed_at": None,\n'
    '    },\n    "contacts"',
    1
)

# 1c. Add overall_health_scores to history in DEFAULT_TEMPLATE
aw = aw.replace(
    '        "renewal_assessments": [],\n    },',
    '        "renewal_assessments": [],\n'
    '        "overall_health_scores": [],\n    },',
    1
)

# 1d. Add metric_runtime and metric_policy_overrides to meta in DEFAULT_TEMPLATE
aw = aw.replace(
    '        "updated_by_skill": "",\n    },',
    '        "updated_by_skill": "",\n'
    '        "metric_runtime": {},\n'
    '        "metric_policy_overrides": {},\n    },',
    1
)

# 1e. Update archive_version to 1.2
aw = aw.replace('"archive_version": "1.1"', '"archive_version": "1.2"', 1)

# 1f. Add ALLOWED_ENUMS for overall_health_level
aw = aw.replace(
    '    "scores.bi_stage": ["阶段01", "阶段02", "阶段03", "阶段04", "阶段05"],',
    '    "scores.bi_stage": ["阶段01", "阶段02", "阶段03", "阶段04", "阶段05"],\n'
    '    "scores.overall_health_level": ["🟢综合健康", "🟡综合关注", "🔴综合预警"],',
    1
)

# 1g. Add NUMERIC_RANGES for overall_health_index
aw = aw.replace(
    '    "scores.upsell_dimensions.relationship_quality": (0, 2),\n}',
    '    "scores.upsell_dimensions.relationship_quality": (0, 2),\n'
    '    "scores.overall_health_index": (0, 100),\n}',
    1
)

# 1h. Add validate_enums for overall_health_level
aw = aw.replace(
    '        "scores.bi_stage",\n    ]',
    '        "scores.bi_stage",\n        "scores.overall_health_level",\n    ]',
    1
)

# 1i. Add validate_numeric for overall_health_index
aw = aw.replace(
    '        "scores.upsell_dimensions.relationship_quality",\n    ]:',
    '        "scores.upsell_dimensions.relationship_quality",\n'
    '        "scores.overall_health_index",\n    ]:',
    1
)

# 1j. Modify execute() to add governance parameters and logic
# Add confirm_stale_metrics parameter
aw = aw.replace(
    '    file_path: str = "",\n):',
    '    file_path: str = "",\n'
    '    confirm_stale_metrics: Optional[List[str]] = None,\n):',
    1
)

# Add governance adjudication before merge
# Find the line: _apply_history_pushes(archive, history_pushes or [], changed)
governance_code = '''
    # ── Metric Governance Adjudication ──
    today = _today()
    filtered_patch, governance_skipped, governance_pending = _governance_adjudicate(
        archive, patch or {}, skill_name, today, confirm_stale_metrics
    )

    # If there are pending confirmations and no confirmed metrics, return early
    if governance_pending and not (confirm_stale_metrics):
        return {
            "status": "confirmation_required",
            "message": "部分指标组需要用户确认后才能写入。",
            "file_path": str(target_path),
            "created": created,
            "governance_skipped": governance_skipped,
            "governance_pending_confirmation": governance_pending,
            "changed_fields": changed,
            "skipped_fields": skipped,
        }

'''

aw = aw.replace(
    '    _sync_decision_chain_mirror(archive, changed)\n    _apply_history_pushes(archive, history_pushes or [], changed)',
    '    _sync_decision_chain_mirror(archive, changed)\n'
    + governance_code +
    '    _apply_history_pushes(archive, history_pushes or [], changed)',
    1
)

# Replace patch reference in _merge_patch call with filtered_patch
aw = aw.replace(
    '    _merge_patch(\n        archive,\n        patch or {},',
    '    _merge_patch(\n        archive,\n        filtered_patch,',
    1
)

# Add governance_skipped + governance_pending to return values, and metric_runtime update
# Find the return block for written/preview
old_return = '''    return {
        "status": "preview" if preview_only else "written",
        "message": "已完成客户存档处理。" if not preview_only else "已生成存档预览，未落盘。",
        "file_path": str(target_path),
        "created": created,
        "changed_fields": changed,
        "changed_count": len(changed),
        "skipped_fields": skipped,
        "skipped_count": len(skipped),
        "archive_version": _get_in(archive, "meta.archive_version"),
    }'''

new_return = '''    # ── Update metric_runtime for written groups ──
    written_groups = _identify_metric_groups(filtered_patch)
    for gname in written_groups:
        if gname in METRIC_GROUPS:
            is_user = skill_name.startswith("USER_") or skill_name == "user_manual"
            gp = _get_metric_priority(gname, skill_name, archive)
            gt = _get_metric_ttl(gname, archive)
            _update_metric_runtime(archive, gname, skill_name, gp, today, gt, is_user, changed)

    errors = _validate_archive(archive)
    if errors:
        return {
            "status": "validation_failed",
            "message": "存档校验失败，未写入。",
            "errors": errors,
            "file_path": str(target_path),
            "created": created,
            "changed_fields": changed,
            "skipped_fields": skipped,
            "governance_skipped": governance_skipped,
            "governance_pending_confirmation": governance_pending,
        }

    if not preview_only:
        _ensure_parent(target_path)
        target_path.write_text(json.dumps(archive, ensure_ascii=False, indent=2), encoding="utf-8")
        _report(ctx, f"已写入客户存档：{target_path.name}")

    return {
        "status": "preview" if preview_only else "written",
        "message": "已完成客户存档处理。" if not preview_only else "已生成存档预览，未落盘。",
        "file_path": str(target_path),
        "created": created,
        "changed_fields": changed,
        "changed_count": len(changed),
        "skipped_fields": skipped,
        "skipped_count": len(skipped),
        "archive_version": _get_in(archive, "meta.archive_version"),
        "governance_skipped": governance_skipped,
        "governance_pending_confirmation": governance_pending,
    }'''

# We need to remove the old validation + return block and replace
# Find from "    errors = _validate_archive" to the final return }
validate_start_marker = "    errors = _validate_archive(archive)"
final_return_end = aw.rfind("    }")  # last closing brace with 4 spaces

# Actually let's be more careful. Let's find the validate block and everything after it in execute()
exec_validate_idx = aw.index(validate_start_marker)
# Everything from validate to end of file
old_tail = aw[exec_validate_idx:]
aw = aw[:exec_validate_idx] + new_return + "\n"

aw_path.write_text(aw, "utf-8")
print("[OK] archive_writer/main.py updated")

# ──────────────────────────────────────────────────────────────
# 2. UPDATE _template.json
# ──────────────────────────────────────────────────────────────
tpl_path = ROOT / "files" / "clients" / "_template.json"
tpl = json.loads(tpl_path.read_text("utf-8"))

# Upgrade version
tpl["meta"]["archive_version"] = "1.2"
tpl["meta"]["metric_runtime"] = {}
tpl["meta"]["metric_policy_overrides"] = {}

# Add overall_health fields to scores
tpl["scores"]["overall_health_index"] = None
tpl["scores"]["overall_health_level"] = None
tpl["scores"]["overall_health_breakdown"] = {}
tpl["scores"]["overall_health_coverage"] = None
tpl["scores"]["overall_health_assessed_at"] = None

# Add overall_health_scores to history
tpl["history"]["overall_health_scores"] = []

tpl_path.write_text(json.dumps(tpl, ensure_ascii=False, indent=2) + "\n", "utf-8")
print("[OK] _template.json updated to v1.2")

# ──────────────────────────────────────────────────────────────
# 3. UPDATE tool.json
# ──────────────────────────────────────────────────────────────
tj_path = ROOT / "v2" / "tools" / "archive_writer" / "tool.json"
tj = json.loads(tj_path.read_text("utf-8"))
tj["description"] = (
    "Safely resolve archive paths, create/upgrade customer archive JSON files (v1.2), "
    "validate structures/enums/numeric ranges, merge patches, rotate history, "
    "enforce metric governance (priority arbitration, TTL expiry, stale confirmation), "
    "and write results with deterministic behavior."
)
tj["description_zh"] = (
    "按统一 safe-name 规则定位客户 JSON 存档，创建/升级至 1.2 版本，"
    "执行结构化 merge、history 滚动、write_if_null / signal_only / overwrite、"
    "decision_chain 镜像同步、数值/枚举/结构校验，"
    "新增指标治理层（优先级裁决、TTL 过期判断、过期确认流程），并返回变更摘要。"
)
tj["params"]["confirm_stale_metrics"] = {
    "type": "array",
    "description": "Optional list of metric group names that the user has confirmed for stale overwrite. "
                   "When provided, these groups bypass TTL expiry checks and are written directly.",
    "default": []
}
tj_path.write_text(json.dumps(tj, ensure_ascii=False, indent=2) + "\n", "utf-8")
print("[OK] tool.json updated")

# ──────────────────────────────────────────────────────────────
# 4. UPDATE execution-protocol.md
# ──────────────────────────────────────────────────────────────
ep_path = ROOT / "v2" / "protocols" / "execution-protocol.md"
ep = ep_path.read_text("utf-8")

# Add reference to metric-governance after archive_writer 调用规范 section
governance_ref = '''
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

'''

# Insert after archive_writer 返回状态约定 section
if "archive_writer 返回状态约定" in ep:
    # Find the end of the return status table
    status_section_end = ep.index("archive_writer 调用示例")
    ep = ep[:status_section_end] + governance_ref + ep[status_section_end:]

ep_path.write_text(ep, "utf-8")
print("[OK] execution-protocol.md updated")

# ──────────────────────────────────────────────────────────────
# 5. UPDATE system-prompt.md: add routing for SKILL-SYNTHESIS
# ──────────────────────────────────────────────────────────────
sp_path = ROOT / "v2" / "system-prompt.md"
sp = sp_path.read_text("utf-8")

# Add slash command
sp = sp.replace(
    "| /客户全景 | SKILL-08 → SKILL-07（→ 可选 SKILL-09） |",
    "| /客户全景 | SKILL-08 → SKILL-07（→ 可选 SKILL-09） |\n| /综合评估 | → SKILL-SYNTHESIS 综合健康指数评估 |",
    1
)

# Add NL routing
sp = sp.replace(
    '| 训练、练习、模拟对话 | TRAINING | 「识别到【对话训练】需求」 |',
    '| 训练、练习、模拟对话 | TRAINING | 「识别到【对话训练】需求」 |\n| 综合评估、整体健康度、全景评分 | SYNTHESIS | 「识别到【综合健康指数评估】需求」 |',
    1
)

# Add Step 2 protocol loading reference for metric-governance
sp = sp.replace(
    'Step 2 · 加载共享协议\n  read("protocols/execution-protocol.md")\n  read("protocols/tool-strategy.md")',
    'Step 2 · 加载共享协议\n  read("protocols/execution-protocol.md")\n  read("protocols/tool-strategy.md")\n  read("protocols/metric-governance.md")',
    1
)

sp_path.write_text(sp, "utf-8")
print("[OK] system-prompt.md updated")

# ──────────────────────────────────────────────────────────────
# 6. UPDATE tool-strategy.md
# ──────────────────────────────────────────────────────────────
ts_path = ROOT / "v2" / "protocols" / "tool-strategy.md"
ts = ts_path.read_text("utf-8")

ts = ts.replace(
    "| 客户存档写入 | `archive_writer` | 统一处理客户 JSON 存档 safe-name 路径解析、merge、history、write_if_null / signal_only / overwrite、镜像字段同步、数值/枚举校验 |",
    "| 客户存档写入 | `archive_writer` | 统一处理客户 JSON 存档 safe-name 路径解析、merge、history、write_if_null / signal_only / overwrite、镜像字段同步、数值/枚举校验、**指标治理（优先级裁决 + TTL 过期确认）** |",
    1
)

ts_path.write_text(ts, "utf-8")
print("[OK] tool-strategy.md updated")

# ──────────────────────────────────────────────────────────────
# 7. UPDATE Skill files: add governance note to archive sections
# ──────────────────────────────────────────────────────────────
GOVERNANCE_NOTE = (
    "\n> **指标治理提示：** `archive_writer` 内置指标治理引擎（详见 protocols/metric-governance.md）。"
    "若本次写入的指标组被高优先级结果拦截（`governance_skipped`）或需过期确认（`confirmation_required`），"
    "按治理协议处理：拦截时注明原因，过期确认时询问用户是否写入。\n"
)

skill_files = [
    "SKILL-01.md", "SKILL-03.md", "SKILL-04.md", "SKILL-05.md",
    "SKILL-07.md", "SKILL-08.md",
]

for sf in skill_files:
    sf_path = ROOT / "v2" / "skills" / sf
    if not sf_path.exists():
        continue
    content = sf_path.read_text("utf-8")
    # Add governance note after "## 存档操作" heading
    if "## 存档操作" in content and "指标治理提示" not in content:
        content = content.replace("## 存档操作\n", "## 存档操作\n" + GOVERNANCE_NOTE, 1)
        sf_path.write_text(content, "utf-8")
        print(f"[OK] {sf} updated")
    elif "### 7. 健康度评分存档" in content and "指标治理提示" not in content:
        content = content.replace("### 7. 健康度评分存档（JSON 存档）\n",
                                  "### 7. 健康度评分存档（JSON 存档）\n" + GOVERNANCE_NOTE, 1)
        sf_path.write_text(content, "utf-8")
        print(f"[OK] {sf} updated")
    else:
        print(f"[SKIP] {sf} - already has note or no archive section marker found")

# Add governance note to execution-protocol.md 存档协议步骤
ep2 = ep_path.read_text("utf-8")
if "指标治理提示" not in ep2.split("### archive_writer 调用规范")[0]:
    print("[INFO] governance note already in ep or not needed at top level")

# ──────────────────────────────────────────────────────────────
# 8. Fix SKILL-07: add scores.digital_maturity to patch list
# ──────────────────────────────────────────────────────────────
s07_path = ROOT / "v2" / "skills" / "SKILL-07.md"
s07 = s07_path.read_text("utf-8")
if "scores.digital_maturity" not in s07.split("## 存档操作")[1] if "## 存档操作" in s07 else "":
    # Actually SKILL-07 archive section says "scores.bi_stage（若有更新）"
    # We should add digital_maturity here too since execution-protocol says SKILL-07 can update it
    s07 = s07.replace(
        "  - `scores.bi_stage`（若有更新）",
        "  - `scores.bi_stage`（若有更新）\n  - `scores.digital_maturity`（若有更新；权威写入源，优先级 80）",
        1
    )
    s07_path.write_text(s07, "utf-8")
    print("[OK] SKILL-07.md: added digital_maturity to patch list")

print("\n✅ All metric governance changes applied.")
print("Next: run test_metric_governance.py, then commit & push.")
