import copy
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SAFE_RE = re.compile(r'[\\/:*?"<>|]+')
EXPECTATION_ACTIVE_STATUSES = {"待确认", "推进中"}
EXPECTATION_SATISFIED_STATUS = "已满足"
EXPECTATION_SHELVED_STATUS = "搁置"

ALLOWED_ENUMS: Dict[str, List[str]] = {
    "scores.health_level": ["🟢绿色安全", "🟡黄色预警", "🔴红色危险", "新客基线"],
    "scores.risk_level": ["🔴严重风险", "🟡中度风险", "🟢低风险"],
    "scores.upsell_maturity_level": ["🟢高度成熟", "🟡基本成熟", "🟠尚未成熟", "🔴不建议增购"],
    "scores.renewal_willingness": ["强", "中", "弱", "未知"],
    "scores.competitor_threat_level": ["🔴高威胁", "🟡中威胁", "🟢低威胁"],
    "scores.digital_maturity": ["L1初始级", "L2单元级", "L3流程级", "L4网络级", "L5生态级"],
    "scores.customer_tier": ["第一层·业务破圈", "第二层·保持触达", "第三层·被动响应"],
    "scores.crm_health_signal.level": ["🟢健康", "🟡需关注", "🔴预警"],
    "scores.bi_stage": ["阶段01", "阶段02", "阶段03", "阶段04", "阶段05"],
    "scores.overall_health_level": ["🟢综合健康", "🟡综合关注", "🔴综合预警"],
    "contacts[].attitude": ["支持", "中立", "抵触", "未知"],
    "contacts[].interaction_depth": ["浅", "中", "深", "未知"],
    "competitor.identified_competitors[].presence_type": ["已上线", "试点中", "POC中", "评估中", "传闻", "未知"],
    "open_items.unresolved[].priority": ["high", "medium", "low"],
    "open_items.unresolved[].status": ["待处理", "进行中", "已完成", "已取消"],
    "customer_expectations.items[].status": ["待确认", "推进中", "已满足", "搁置"],
    "customer_expectations.items[].priority": ["high", "medium", "low"],
    "customer_expectations.items[].source_type": ["skill_08", "user_manual"],
}

NUMERIC_RANGES: Dict[str, Tuple[float, float]] = {
    "scores.health_total": (0, 100),
    "scores.health_dimensions.product_depth": (0, 25),
    "scores.health_dimensions.relationship": (0, 20),
    "scores.health_dimensions.value_realization": (0, 20),
    "scores.health_dimensions.growth_potential": (0, 15),
    "scores.health_dimensions.risk_signal": (0, 10),
    "scores.health_dimensions.external_health": (0, 10),
    "scores.upsell_maturity_score": (0, 10),
    "scores.upsell_dimensions.usage_maturity": (0, 2),
    "scores.upsell_dimensions.need_clarity": (0, 2),
    "scores.upsell_dimensions.budget_window": (0, 2),
    "scores.upsell_dimensions.decision_chain": (0, 2),
    "scores.upsell_dimensions.relationship_quality": (0, 2),
    "scores.overall_health_index": (0, 100),
}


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
            is_exact = path in field_prefixes or any(path.startswith(fp + ".") for fp in field_prefixes)
            is_parent = isinstance(v, dict) and any(fp.startswith(path + ".") for fp in field_prefixes)
            if is_exact:
                continue  # field belongs to group → remove
            if is_parent:
                cleaned = _clean(v, path)
                if cleaned:
                    result[k] = cleaned
                continue
            if isinstance(v, dict):
                result[k] = copy.deepcopy(v)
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


DEFAULT_TEMPLATE = {
    "meta": {
        "archive_version": "1.2",
        "created_at": "",
        "updated_at": "",
        "updated_by_skill": "",
        "metric_runtime": {},
        "metric_policy_overrides": {},
    },
    "basic": {
        "customer_name": "",
        "credit_code": None,
        "industry": None,
        "sub_industry": None,
        "enterprise_scale": None,
        "employee_count": None,
        "industry_position": None,
        "contract_amount": None,
        "contract_expiry": None,
        "service_fee_amount": None,
        "decision_chain": {
            "path": [],
            "updated_at": None,
        },
    },
    "scores": {
        "health_total": None,
        "health_level": None,
        "crm_health_signal": {
            "level": None,
            "follow_up_frequency": None,
            "sentiment": None,
            "external_risk": None,
            "assessed_at": None,
            "source": None,
            "reason": None,
            "evidence": [],
        },
        "health_dimensions": {
            "product_depth": None,
            "relationship": None,
            "value_realization": None,
            "growth_potential": None,
            "risk_signal": None,
            "external_health": None,
        },
        "health_击穿触发": None,
        "health_scored_at": None,
        "risk_level": None,
        "risk_hit_conditions": [],
        "risk_root_cause": None,
        "risk_assessed_at": None,
        "upsell_maturity_score": None,
        "upsell_maturity_level": None,
        "upsell_dimensions": {
            "usage_maturity": None,
            "need_clarity": None,
            "budget_window": None,
            "decision_chain": None,
            "relationship_quality": None,
        },
        "upsell_assessed_at": None,
        "renewal_willingness": None,
        "renewal_start_date": None,
        "renewal_assessed_at": None,
        "competitor_threat_level": None,
        "customer_tier": None,
        "tier_assessed_at": None,
        "digital_maturity": None,
        "bi_stage": None,
        "overall_health_index": None,
        "overall_health_level": None,
        "overall_health_breakdown": {},
        "overall_health_coverage": None,
        "overall_health_assessed_at": None,
    },
    "contacts": [],
    "decision_chain": {
        "path": [],
        "updated_at": None,
    },
    "products": {
        "current_products": [],
        "editor_count": None,
        "dau": None,
        "dau_trend": None,
        "active_scenes_count": None,
        "covered_departments": [],
        "core_value_points": [],
    },
    "competitor": {
        "identified_competitors": [],
        "overall_threat_level": None,
    },
    "history": {
        "health_scores": [],
        "risk_assessments": [],
        "tier_changes": [],
        "upsell_assessments": [],
        "renewal_assessments": [],
        "overall_health_scores": [],
        "expectation_changes": [],
    },
    "open_items": {
        "unresolved": [],
        "next_actions": [],
    },
    "customer_expectations": {
        "schema_version": "1.0",
        "items": [],
        "summary": {
            "active_count": 0,
            "satisfied_count": 0,
            "shelved_count": 0,
            "pending_confirm_count": 0,
        },
        "updated_at": None,
        "updated_by": None,
    },
    "notes": [],
}


def _report(ctx, message: str) -> None:
    reporter = getattr(ctx, "report_progress", None)
    if callable(reporter):
        try:
            reporter(message)
        except Exception:
            pass


def _today() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d")


def _safe_name(name: str) -> str:
    name = (name or "未命名客户").strip()
    name = SAFE_RE.sub("_", name)
    name = re.sub(r"\s+", "_", name)
    return name[:80] or "未命名客户"


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _default_file_path(customer_name: str) -> Path:
    return _repo_root() / "files" / "clients" / f"{_safe_name(customer_name)}.json"


def _permission_matrix_path() -> Path:
    return _repo_root() / "v3" / "shared" / "skill-permission-matrix.json"


def _skill_requires_human_verification(skill_name: str) -> bool:
    path = _permission_matrix_path()
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False

    aliases = {skill_name, (skill_name or "").upper()}
    if (skill_name or "").lower() == "user_manual":
        aliases.add("USER_MANUAL")

    for row in data.get("rows", []):
        if row.get("skill_name") in aliases:
            return bool(row.get("human_verification_required", False))
    return False


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _load_template() -> Dict[str, Any]:
    template_path = _repo_root() / "files" / "clients" / "_template.json"
    if template_path.exists():
        try:
            return json.loads(template_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return copy.deepcopy(DEFAULT_TEMPLATE)


def _load_archive(path: Path, create_if_missing: bool) -> Tuple[Dict[str, Any], bool]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")), False
    if not create_if_missing:
        raise FileNotFoundError(str(path))
    return _load_template(), True


def _is_empty(value: Any) -> bool:
    return value in (None, "", [], {})


def _path_parts(path: str) -> List[str]:
    return [part for part in (path or "").split(".") if part]


def _get_in(data: Dict[str, Any], path: str, default=None):
    current = data
    for part in _path_parts(path):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def _set_in(data: Dict[str, Any], path: str, value: Any) -> None:
    parts = _path_parts(path)
    current = data
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    if parts:
        current[parts[-1]] = value


def _deep_resolve(value: Any, source: Dict[str, Any]):
    if isinstance(value, str) and value.startswith("$"):
        return copy.deepcopy(_get_in(source, value[1:]))
    if isinstance(value, dict):
        return {k: _deep_resolve(v, source) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep_resolve(v, source) for v in value]
    return copy.deepcopy(value)


def _merge_defaults(target: Any, defaults: Any, path: str, changed: List[str]) -> Any:
    if isinstance(defaults, dict):
        if not isinstance(target, dict):
            if path:
                changed.append(path)
            return copy.deepcopy(defaults)
        for key, default_value in defaults.items():
            child_path = f"{path}.{key}" if path else key
            if key not in target:
                target[key] = copy.deepcopy(default_value)
                changed.append(child_path)
            else:
                target[key] = _merge_defaults(target[key], default_value, child_path, changed)
        return target
    if isinstance(defaults, list):
        if target is None:
            if path:
                changed.append(path)
            return copy.deepcopy(defaults)
        return target
    if target is None:
        if path:
            changed.append(path)
        return copy.deepcopy(defaults)
    return target


def _normalize_decision_chain(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        path = value.get("path")
        updated_at = value.get("updated_at")
        if path is None:
            path = []
        if not isinstance(path, list):
            path = [path]
        return {"path": copy.deepcopy(path), "updated_at": updated_at}
    if isinstance(value, list):
        return {"path": copy.deepcopy(value), "updated_at": None}
    return {"path": [], "updated_at": None}


def _sync_decision_chain_mirror(archive: Dict[str, Any], changed: List[str]) -> None:
    top = _normalize_decision_chain(_get_in(archive, "decision_chain"))
    basic = _normalize_decision_chain(_get_in(archive, "basic.decision_chain"))

    top_changed = any(path == "decision_chain" or path.startswith("decision_chain.") for path in changed)
    basic_changed = any(path == "basic.decision_chain" or path.startswith("basic.decision_chain.") for path in changed)

    canonical = top
    if basic_changed and not top_changed:
        canonical = basic
    elif not top.get("path") and top.get("updated_at") is None and (basic.get("path") or basic.get("updated_at") is not None):
        canonical = basic

    if _get_in(archive, "decision_chain") != canonical:
        _set_in(archive, "decision_chain", copy.deepcopy(canonical))
        if "decision_chain" not in changed:
            changed.append("decision_chain")
    if _get_in(archive, "basic.decision_chain") != canonical:
        _set_in(archive, "basic.decision_chain", copy.deepcopy(canonical))
        if "basic.decision_chain" not in changed:
            changed.append("basic.decision_chain")


def _rule_for(path: str, write_rules: Dict[str, str]) -> str:
    if path in write_rules:
        return write_rules[path]
    best_prefix = ""
    best_rule = "write"
    for prefix, rule in write_rules.items():
        if path == prefix or path.startswith(prefix + "."):
            if len(prefix) > len(best_prefix):
                best_prefix = prefix
                best_rule = rule
    return best_rule if best_rule in {"write", "write_if_null", "signal_only", "overwrite"} else "write"


def _array_rule_for(path: str, array_rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    for rule in array_rules or []:
        if rule.get("path") == path:
            return rule
    return {}


def _merge_unique_list(existing: Any, incoming: Any) -> List[Any]:
    result: List[Any] = []
    seen = set()
    for source in [existing, incoming]:
        if not isinstance(source, list):
            continue
        for item in source:
            token = json.dumps(item, ensure_ascii=False, sort_keys=True) if isinstance(item, (dict, list)) else repr(item)
            if token in seen:
                continue
            seen.add(token)
            result.append(copy.deepcopy(item))
    return result


def _normalize_text(value: Any) -> str:
    if value in (None, ""):
        return ""
    return str(value).strip()


def _normalize_simple_list(value: Any) -> List[Any]:
    if value in (None, "", []):
        return []
    if isinstance(value, list):
        result: List[Any] = []
        for item in value:
            if item in (None, "", [], {}):
                continue
            result.append(copy.deepcopy(item) if isinstance(item, (dict, list)) else str(item).strip())
        return result
    return [str(value).strip()]


def _expectation_source_for_skill(skill_name: str, incoming_source: Any = None) -> str:
    source = _normalize_text(incoming_source)
    if source:
        return source
    skill = (skill_name or "").strip().upper()
    if skill.startswith("USER_") or skill == "USER_MANUAL":
        return "user_manual"
    return "skill_08"


def _normalize_expectation_id(title: str, explicit_id: Any = None) -> str:
    explicit = _normalize_text(explicit_id)
    if explicit:
        return explicit
    seed = (title or "待确认预期").strip().lower().encode("utf-8")
    digest = hashlib.md5(seed).hexdigest()[:10]
    return f"exp_{digest}"


def _expectation_archived_flag(status: Any, explicit_archived: Any = None, existing_archived: Any = None) -> bool:
    if explicit_archived is not None:
        return bool(explicit_archived)
    normalized_status = _normalize_text(status)
    if normalized_status == EXPECTATION_SHELVED_STATUS:
        return True
    if normalized_status in EXPECTATION_ACTIVE_STATUSES or normalized_status == EXPECTATION_SATISFIED_STATUS:
        return False
    return bool(existing_archived)


def _normalize_expectation_item_input(incoming_item: Any, skill_name: str, today: str, existing_item: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    raw = copy.deepcopy(incoming_item) if isinstance(incoming_item, dict) else {"title": _normalize_text(incoming_item)}
    existing_item = existing_item if isinstance(existing_item, dict) else {}

    title = _normalize_text(raw.get("title") or raw.get("name"))
    detail = _normalize_text(raw.get("detail") or raw.get("description"))
    if not title and detail:
        title = detail[:40]
    if not title:
        title = "待确认预期"

    expectation_id = _normalize_expectation_id(title, raw.get("expectation_id") or existing_item.get("expectation_id"))
    status = _normalize_text(raw.get("status") or existing_item.get("status") or "待确认")
    priority = _normalize_text(raw.get("priority") or existing_item.get("priority") or "medium")
    source_type = _expectation_source_for_skill(skill_name, raw.get("source_type") or existing_item.get("source_type"))

    manual_override = bool(existing_item.get("manual_override", False))
    if "manual_override" in raw:
        manual_override = bool(raw.get("manual_override"))
    if source_type == "user_manual":
        manual_override = True

    normalized = {
        "expectation_id": expectation_id,
        "title": title,
        "detail": detail,
        "status": status,
        "priority": priority,
        "source_type": source_type,
        "manual_override": manual_override,
        "first_seen_at": raw.get("first_seen_at") or existing_item.get("first_seen_at") or today,
        "last_seen_at": raw.get("last_seen_at") or today,
        "last_manual_updated_at": raw.get("last_manual_updated_at") or existing_item.get("last_manual_updated_at"),
        "last_updated_at": today,
        "last_updated_by": skill_name,
        "evidence": _normalize_simple_list(raw.get("evidence")),
        "linked_actions": _normalize_simple_list(raw.get("linked_actions")),
    }
    if source_type == "user_manual":
        normalized["last_manual_updated_at"] = today
    normalized["archived"] = _expectation_archived_flag(
        normalized.get("status"),
        raw.get("archived") if "archived" in raw else None,
        existing_item.get("archived")
    )
    return normalized


def _prepare_customer_expectations_patch(patch: Dict[str, Any], archive: Dict[str, Any], skill_name: str, today: str) -> Dict[str, Any]:
    prepared = copy.deepcopy(patch or {})
    expectations = prepared.get("customer_expectations")
    if not isinstance(expectations, dict):
        return prepared

    raw_items = expectations.get("items")
    if not isinstance(raw_items, list):
        for managed_field in ["summary", "updated_at", "updated_by"]:
            expectations.pop(managed_field, None)
        prepared["customer_expectations"] = expectations
        return prepared

    existing_items = _get_in(archive, "customer_expectations.items", [])
    existing_by_id: Dict[str, Dict[str, Any]] = {}
    existing_by_title: Dict[str, Dict[str, Any]] = {}
    if isinstance(existing_items, list):
        for item in existing_items:
            if not isinstance(item, dict):
                continue
            item_id = _normalize_text(item.get("expectation_id"))
            item_title = _normalize_text(item.get("title")).lower()
            if item_id:
                existing_by_id[item_id] = item
            if item_title:
                existing_by_title[item_title] = item

    normalized_items: List[Dict[str, Any]] = []
    for item in raw_items:
        probe_title = _normalize_text(item.get("title") if isinstance(item, dict) else item)
        probe_id = _normalize_expectation_id(probe_title or "待确认预期", item.get("expectation_id") if isinstance(item, dict) else None)
        existing_item = existing_by_id.get(probe_id) or existing_by_title.get(probe_title.lower())
        normalized_items.append(_normalize_expectation_item_input(item, skill_name, today, existing_item))

    expectations["items"] = normalized_items
    for managed_field in ["summary", "updated_at", "updated_by"]:
        expectations.pop(managed_field, None)
    prepared["customer_expectations"] = expectations
    return prepared


def _merge_expectation_item(existing_item: Dict[str, Any], incoming_item: Dict[str, Any]) -> Dict[str, Any]:
    merged = copy.deepcopy(existing_item)
    merged.update(copy.deepcopy(incoming_item))

    if existing_item.get("manual_override") and incoming_item.get("source_type") != "user_manual":
        protected_fields = [
            "title", "detail", "status", "priority", "manual_override",
            "archived", "last_manual_updated_at"
        ]
        for field in protected_fields:
            if field in existing_item:
                merged[field] = copy.deepcopy(existing_item.get(field))
        if "source_type" in existing_item:
            merged["source_type"] = existing_item.get("source_type")
        merged["manual_override"] = True
        merged["evidence"] = _merge_unique_list(existing_item.get("evidence", []), incoming_item.get("evidence", []))
        merged["linked_actions"] = _merge_unique_list(existing_item.get("linked_actions", []), incoming_item.get("linked_actions", []))
        if incoming_item.get("last_seen_at"):
            merged["last_seen_at"] = incoming_item.get("last_seen_at")
        if incoming_item.get("last_updated_at"):
            merged["last_updated_at"] = incoming_item.get("last_updated_at")
        if incoming_item.get("last_updated_by"):
            merged["last_updated_by"] = incoming_item.get("last_updated_by")
        if not merged.get("first_seen_at"):
            merged["first_seen_at"] = incoming_item.get("first_seen_at") or existing_item.get("first_seen_at")
        merged["archived"] = _expectation_archived_flag(merged.get("status"), existing_archived=existing_item.get("archived"))
        return merged

    merged["evidence"] = _merge_unique_list(existing_item.get("evidence", []), incoming_item.get("evidence", []))
    if "linked_actions" in existing_item or "linked_actions" in incoming_item:
        merged["linked_actions"] = _merge_unique_list(existing_item.get("linked_actions", []), incoming_item.get("linked_actions", []))
    if not merged.get("first_seen_at"):
        merged["first_seen_at"] = incoming_item.get("first_seen_at") or existing_item.get("first_seen_at")
    merged["archived"] = _expectation_archived_flag(
        merged.get("status"),
        incoming_item.get("archived") if isinstance(incoming_item, dict) and "archived" in incoming_item else None,
        existing_item.get("archived")
    )
    return merged


def _merge_array(existing: Any, incoming: List[Any], path: str, array_rules: List[Dict[str, Any]]):
    rule = _array_rule_for(path, array_rules)
    mode = rule.get("mode", "replace")
    if not isinstance(existing, list):
        existing = []
    if mode == "append":
        return copy.deepcopy(existing) + copy.deepcopy(incoming)
    if mode == "upsert_by_key":
        key = rule.get("key")
        if not key:
            return copy.deepcopy(incoming)
        result = copy.deepcopy(existing)
        index_map = {}
        for idx, item in enumerate(result):
            if isinstance(item, dict) and item.get(key) not in (None, ""):
                index_map[item.get(key)] = idx
        for item in incoming:
            if not isinstance(item, dict) or item.get(key) in (None, ""):
                result.append(copy.deepcopy(item))
                continue
            token = item.get(key)
            if token in index_map and isinstance(result[index_map[token]], dict):
                if path == "customer_expectations.items":
                    merged = _merge_expectation_item(result[index_map[token]], item)
                else:
                    merged = copy.deepcopy(result[index_map[token]])
                    merged.update(copy.deepcopy(item))
                result[index_map[token]] = merged
            else:
                index_map[token] = len(result)
                result.append(copy.deepcopy(item))
        return result
    return copy.deepcopy(incoming)


def _merge_patch(target: Dict[str, Any], patch: Dict[str, Any], base_path: str, write_rules: Dict[str, str], array_rules: List[Dict[str, Any]], changed: List[str], skipped: List[str]) -> None:
    for key, incoming in (patch or {}).items():
        path = f"{base_path}.{key}" if base_path else key
        existing = target.get(key) if isinstance(target, dict) else None
        rule = _rule_for(path, write_rules)

        if rule == "write_if_null" and not _is_empty(existing):
            skipped.append(path)
            continue

        if isinstance(incoming, dict):
            if rule == "overwrite":
                if existing != incoming:
                    target[key] = copy.deepcopy(incoming)
                    changed.append(path)
                continue
            if not isinstance(existing, dict):
                target[key] = {}
                existing = target[key]
            _merge_patch(existing, incoming, path, write_rules, array_rules, changed, skipped)
            continue

        if isinstance(incoming, list):
            merged = copy.deepcopy(incoming) if rule == "overwrite" else _merge_array(existing, incoming, path, array_rules)
            if existing != merged:
                target[key] = merged
                changed.append(path)
            continue

        if existing != incoming:
            target[key] = copy.deepcopy(incoming)
            changed.append(path)


def _apply_history_pushes(archive: Dict[str, Any], history_pushes: List[Dict[str, Any]], changed: List[str]) -> None:
    for spec in history_pushes or []:
        history_path = spec.get("history_path")
        if not history_path:
            continue
        when_paths = spec.get("when_paths") or []
        should_push = True
        for path in when_paths:
            if _is_empty(_get_in(archive, path)):
                should_push = False
                break
        if not should_push:
            continue

        snapshot = _deep_resolve(spec.get("snapshot", {}), archive)
        existing = _get_in(archive, history_path, [])
        if not isinstance(existing, list):
            existing = []
        new_history = [snapshot] + existing
        max_length = int(spec.get("max_length", 12) or 12)
        new_history = new_history[:max_length]
        _set_in(archive, history_path, new_history)
        changed.append(history_path)


def _validate_dates(obj: Any, prefix: str, errors: List[str]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            next_prefix = f"{prefix}.{key}" if prefix else key
            if isinstance(value, str) and value:
                key_lower = key.lower()
                looks_like_date = key_lower.endswith("_at") or key_lower.endswith("_date") or key_lower == "date" or key in {
                    "contract_expiry", "first_detected", "last_updated", "deadline", "source_date", "last_interaction"
                }
                if looks_like_date and not (DATE_RE.match(value) or "T" in value or " " in value):
                    errors.append(f"日期字段格式非法：{next_prefix}={value}")
            _validate_dates(value, next_prefix, errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _validate_dates(item, f"{prefix}[{idx}]", errors)


def _validate_history_lengths(archive: Dict[str, Any], errors: List[str]) -> None:
    history = archive.get("history", {})
    if not isinstance(history, dict):
        return
    for key, value in history.items():
        if isinstance(value, list) and len(value) > 12:
            errors.append(f"history.{key} 长度超过 12")


def _validate_enum(path: str, value: Any, errors: List[str]) -> None:
    allowed = ALLOWED_ENUMS.get(path)
    if value in (None, "") or not allowed:
        return
    if value not in allowed:
        errors.append(f"枚举字段非法：{path}={value}")


def _validate_enums(archive: Dict[str, Any], errors: List[str]) -> None:
    direct_paths = [
        "scores.health_level",
        "scores.risk_level",
        "scores.upsell_maturity_level",
        "scores.renewal_willingness",
        "scores.competitor_threat_level",
        "scores.digital_maturity",
        "scores.customer_tier",
        "scores.crm_health_signal.level",
        "scores.bi_stage",
        "scores.overall_health_level",
    ]
    for path in direct_paths:
        _validate_enum(path, _get_in(archive, path), errors)

    contacts = archive.get("contacts", [])
    if isinstance(contacts, list):
        for item in contacts:
            if not isinstance(item, dict):
                continue
            _validate_enum("contacts[].attitude", item.get("attitude"), errors)
            _validate_enum("contacts[].interaction_depth", item.get("interaction_depth"), errors)

    competitors = _get_in(archive, "competitor.identified_competitors", [])
    if isinstance(competitors, list):
        for item in competitors:
            if not isinstance(item, dict):
                continue
            _validate_enum("competitor.identified_competitors[].presence_type", item.get("presence_type"), errors)

    unresolved = _get_in(archive, "open_items.unresolved", [])
    if isinstance(unresolved, list):
        for item in unresolved:
            if not isinstance(item, dict):
                continue
            _validate_enum("open_items.unresolved[].priority", item.get("priority"), errors)
            _validate_enum("open_items.unresolved[].status", item.get("status"), errors)

    customer_expectations = _get_in(archive, "customer_expectations.items", [])
    if isinstance(customer_expectations, list):
        for item in customer_expectations:
            if not isinstance(item, dict):
                continue
            _validate_enum("customer_expectations.items[].status", item.get("status"), errors)
            _validate_enum("customer_expectations.items[].priority", item.get("priority"), errors)
            _validate_enum("customer_expectations.items[].source_type", item.get("source_type"), errors)


def _validate_structure(archive: Dict[str, Any], errors: List[str]) -> None:
    crm_signal = _get_in(archive, "scores.crm_health_signal")
    if not isinstance(crm_signal, dict):
        errors.append("scores.crm_health_signal 必须为 object")

    top_chain = _get_in(archive, "decision_chain")
    if not isinstance(top_chain, dict):
        errors.append("decision_chain 必须为 object")
    elif not isinstance(top_chain.get("path"), list):
        errors.append("decision_chain.path 必须为数组")

    basic_chain = _get_in(archive, "basic.decision_chain")
    if not isinstance(basic_chain, dict):
        errors.append("basic.decision_chain 必须为 object")
    elif not isinstance(basic_chain.get("path"), list):
        errors.append("basic.decision_chain.path 必须为数组")

    expectations = _get_in(archive, "customer_expectations")
    if expectations is not None and not isinstance(expectations, dict):
        errors.append("customer_expectations 必须为 object")
    elif isinstance(expectations, dict):
        if not isinstance(expectations.get("items", []), list):
            errors.append("customer_expectations.items 必须为数组")
        summary = expectations.get("summary", {})
        if summary is not None and not isinstance(summary, dict):
            errors.append("customer_expectations.summary 必须为 object")


def _validate_number_range(path: str, value: Any, errors: List[str]) -> None:
    if value in (None, ""):
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"数值字段类型非法：{path}={value}")
        return
    low, high = NUMERIC_RANGES[path]
    if value < low or value > high:
        errors.append(f"数值字段越界：{path}={value}（允许范围 {low}-{high}）")


def _validate_numeric_ranges(archive: Dict[str, Any], errors: List[str]) -> None:
    for path in [
        "scores.health_total",
        "scores.health_dimensions.product_depth",
        "scores.health_dimensions.relationship",
        "scores.health_dimensions.value_realization",
        "scores.health_dimensions.growth_potential",
        "scores.health_dimensions.risk_signal",
        "scores.health_dimensions.external_health",
        "scores.upsell_maturity_score",
        "scores.upsell_dimensions.usage_maturity",
        "scores.upsell_dimensions.need_clarity",
        "scores.upsell_dimensions.budget_window",
        "scores.upsell_dimensions.decision_chain",
        "scores.upsell_dimensions.relationship_quality",
        "scores.overall_health_index",
    ]:
        _validate_number_range(path, _get_in(archive, path), errors)


def _sync_customer_expectations_summary(archive: Dict[str, Any], skill_name: str, today: str, changed: List[str]) -> None:
    expectations = _get_in(archive, "customer_expectations")
    if not isinstance(expectations, dict):
        return
    items = expectations.get("items", [])
    if not isinstance(items, list):
        return

    active_count = sum(1 for item in items if isinstance(item, dict) and not item.get("archived") and item.get("status") in EXPECTATION_ACTIVE_STATUSES)
    satisfied_count = sum(1 for item in items if isinstance(item, dict) and item.get("status") == EXPECTATION_SATISFIED_STATUS)
    shelved_count = sum(1 for item in items if isinstance(item, dict) and (item.get("status") == EXPECTATION_SHELVED_STATUS or item.get("archived")))
    pending_confirm_count = sum(1 for item in items if isinstance(item, dict) and item.get("status") == "待确认")

    summary = {
        "active_count": active_count,
        "satisfied_count": satisfied_count,
        "shelved_count": shelved_count,
        "pending_confirm_count": pending_confirm_count,
    }
    if expectations.get("summary") != summary:
        expectations["summary"] = summary
        if "customer_expectations.summary" not in changed:
            changed.append("customer_expectations.summary")

    if any(path == "customer_expectations.items" or path.startswith("customer_expectations.items") for path in changed):
        if expectations.get("updated_at") != today:
            expectations["updated_at"] = today
            if "customer_expectations.updated_at" not in changed:
                changed.append("customer_expectations.updated_at")
        if expectations.get("updated_by") != skill_name:
            expectations["updated_by"] = skill_name
            if "customer_expectations.updated_by" not in changed:
                changed.append("customer_expectations.updated_by")


def _tool_result(status: str, message: str, **extra) -> Dict[str, Any]:
    defaults = {
        "written": {
            "error_code": None,
            "retryable": False,
            "fallback_action": "continue",
            "user_message_template": "客户存档已写入，可继续后续流程。",
        },
        "preview": {
            "error_code": None,
            "retryable": False,
            "fallback_action": "wait_for_confirmation",
            "user_message_template": "已生成客户存档预览，等待确认后提交。",
        },
        "skipped": {
            "error_code": "ARCHIVE_SKIPPED",
            "retryable": False,
            "fallback_action": "continue_without_archive",
            "user_message_template": "⚠️ 存档未写入：{reason}",
        },
        "validation_failed": {
            "error_code": "ARCHIVE_VALIDATION_FAILED",
            "retryable": True,
            "fallback_action": "repair_patch_and_retry",
            "user_message_template": "⚠️ 存档写入失败：{reason}",
        },
        "error": {
            "error_code": "ARCHIVE_EXECUTION_ERROR",
            "retryable": True,
            "fallback_action": "inspect_input_or_retry",
            "user_message_template": "⚠️ 存档工具执行异常：{reason}",
        },
        "awaiting_human_verification": {
            "error_code": "ARCHIVE_HUMAN_VERIFICATION_REQUIRED",
            "retryable": True,
            "fallback_action": "wait_for_human_verification",
            "user_message_template": "⚠️ 当前场景要求人工校验，确认后再以 human_verified=1 提交。",
        },
        "confirmation_required": {
            "error_code": "ARCHIVE_STALE_CONFIRMATION_REQUIRED",
            "retryable": True,
            "fallback_action": "ask_user_confirmation",
            "user_message_template": "⚠️ 部分指标已过期且新旧值不同，需要用户确认后再写入。",
        },
    }
    result = {"status": status, "message": message}
    result.update(defaults.get(status, {}))
    result.update(extra)
    return result


def _validate_archive(archive: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    customer_name = _get_in(archive, "basic.customer_name")
    if not isinstance(customer_name, str) or not customer_name.strip():
        errors.append("basic.customer_name 不能为空")
    _validate_dates(archive, "", errors)
    _validate_history_lengths(archive, errors)
    _validate_structure(archive, errors)
    _validate_enums(archive, errors)
    _validate_numeric_ranges(archive, errors)
    return errors


async def execute(
    ctx,
    customer_name: str,
    skill_name: str,
    patch: Optional[Dict[str, Any]] = None,
    write_rules: Optional[Dict[str, str]] = None,
    history_pushes: Optional[List[Dict[str, Any]]] = None,
    array_merge_rules: Optional[List[Dict[str, Any]]] = None,
    create_if_missing: bool = True,
    preview_only: bool = False,
    file_path: str = "",
    confirm_stale_metrics: Optional[List[str]] = None,
    human_verified: int = 0,
):
    customer_name = (customer_name or "").strip()
    skill_name = (skill_name or "").strip()
    if not customer_name:
        return _tool_result("error", "customer_name 不能为空。")
    if not skill_name:
        return _tool_result("error", "skill_name 不能为空。")

    target_path = Path(file_path).expanduser() if file_path else _default_file_path(customer_name)
    _report(ctx, f"准备处理客户存档：{target_path.name}")
    human_verification_required = _skill_requires_human_verification(skill_name)

    try:
        archive, created = _load_archive(target_path, create_if_missing=create_if_missing)
    except FileNotFoundError:
        return _tool_result(
            "skipped",
            f"存档不存在且 create_if_missing=false：{target_path}",
            file_path=str(target_path),
        )
    except Exception as exc:
        return _tool_result(
            "error",
            f"读取存档失败：{exc}",
            file_path=str(target_path),
        )

    if not isinstance(archive, dict):
        return _tool_result(
            "error",
            "存档内容不是合法 JSON object。",
            file_path=str(target_path),
        )

    changed: List[str] = []
    skipped: List[str] = []

    archive = _merge_defaults(archive, copy.deepcopy(DEFAULT_TEMPLATE), "", changed)

    if _is_empty(_get_in(archive, "basic.customer_name")):
        _set_in(archive, "basic.customer_name", customer_name)
        changed.append("basic.customer_name")

    if _get_in(archive, "meta.archive_version") != "1.2":
        _set_in(archive, "meta.archive_version", "1.2")
        if "meta.archive_version" not in changed:
            changed.append("meta.archive_version")
    if _is_empty(_get_in(archive, "meta.created_at")):
        _set_in(archive, "meta.created_at", _today())
        if "meta.created_at" not in changed:
            changed.append("meta.created_at")

    _sync_decision_chain_mirror(archive, changed)

    # ── Metric Governance Adjudication ──
    today = _today()
    filtered_patch, governance_skipped, governance_pending = _governance_adjudicate(
        archive, patch or {}, skill_name, today, confirm_stale_metrics
    )
    filtered_patch = _prepare_customer_expectations_patch(filtered_patch, archive, skill_name, today)

    # If there are pending confirmations and no confirmed metrics, return early
    if governance_pending and not (confirm_stale_metrics):
        return _tool_result(
            "confirmation_required",
            "部分指标组需要用户确认后才能写入。",
            file_path=str(target_path),
            created=created,
            governance_skipped=governance_skipped,
            governance_pending_confirmation=governance_pending,
            changed_fields=changed,
            skipped_fields=skipped,
        )

    _apply_history_pushes(archive, history_pushes or [], changed)
    _merge_patch(
        archive,
        filtered_patch,
        "",
        write_rules or {},
        array_merge_rules or [],
        changed,
        skipped,
    )
    _sync_decision_chain_mirror(archive, changed)
    _sync_customer_expectations_summary(archive, skill_name, today, changed)

    _set_in(archive, "meta.updated_at", _today())
    _set_in(archive, "meta.updated_by_skill", skill_name)
    if "meta.updated_at" not in changed:
        changed.append("meta.updated_at")
    if "meta.updated_by_skill" not in changed:
        changed.append("meta.updated_by_skill")

    # ── Update metric_runtime for written groups ──
    written_groups = _identify_metric_groups(filtered_patch)
    for gname in written_groups:
        if gname in METRIC_GROUPS:
            is_user = skill_name.startswith("USER_") or skill_name == "user_manual"
            gp = _get_metric_priority(gname, skill_name, archive)
            gt = _get_metric_ttl(gname, archive)
            _update_metric_runtime(archive, gname, skill_name, gp, today, gt, is_user, changed)

    errors = _validate_archive(archive)
    if errors:
        return _tool_result(
            "validation_failed",
            "存档校验失败，未写入。",
            errors=errors,
            file_path=str(target_path),
            created=created,
            changed_fields=changed,
            skipped_fields=skipped,
            governance_skipped=governance_skipped,
            governance_pending_confirmation=governance_pending,
        )

    if human_verification_required and int(human_verified or 0) != 1 and not preview_only:
        return _tool_result(
            "awaiting_human_verification",
            "当前场景要求人工校验；未传 human_verified=1，本次仅生成预览，不执行 JSON 提交。",
            file_path=str(target_path),
            created=created,
            changed_fields=changed,
            changed_count=len(changed),
            skipped_fields=skipped,
            skipped_count=len(skipped),
            archive_version=_get_in(archive, "meta.archive_version"),
            governance_skipped=governance_skipped,
            governance_pending_confirmation=governance_pending,
            human_verification_required=True,
            human_verified=0,
        )

    if not preview_only:
        _ensure_parent(target_path)
        target_path.write_text(json.dumps(archive, ensure_ascii=False, indent=2), encoding="utf-8")
        _report(ctx, f"已写入客户存档：{target_path.name}")

    return _tool_result(
        "preview" if preview_only else "written",
        "已完成客户存档处理。" if not preview_only else "已生成存档预览，未落盘。",
        file_path=str(target_path),
        created=created,
        changed_fields=changed,
        changed_count=len(changed),
        skipped_fields=skipped,
        skipped_count=len(skipped),
        archive_version=_get_in(archive, "meta.archive_version"),
        governance_skipped=governance_skipped,
        governance_pending_confirmation=governance_pending,
        human_verification_required=human_verification_required,
        human_verified=1 if int(human_verified or 0) == 1 else 0,
    )
