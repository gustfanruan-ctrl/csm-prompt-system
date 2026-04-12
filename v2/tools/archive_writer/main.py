import copy
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SAFE_RE = re.compile(r'[\\/:*?"<>|]+')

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
    "contacts[].attitude": ["支持", "中立", "抵触", "未知"],
    "contacts[].interaction_depth": ["浅", "中", "深", "未知"],
    "competitor.identified_competitors[].presence_type": ["已上线", "试点中", "POC中", "评估中", "传闻", "未知"],
    "open_items.unresolved[].priority": ["high", "medium", "low"],
    "open_items.unresolved[].status": ["待处理", "进行中", "已完成", "已取消"],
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
}

DEFAULT_TEMPLATE = {
    "meta": {
        "archive_version": "1.1",
        "created_at": "",
        "updated_at": "",
        "updated_by_skill": "",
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
    },
    "open_items": {
        "unresolved": [],
        "next_actions": [],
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
    ]:
        _validate_number_range(path, _get_in(archive, path), errors)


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
):
    customer_name = (customer_name or "").strip()
    skill_name = (skill_name or "").strip()
    if not customer_name:
        return {"status": "error", "message": "customer_name 不能为空。"}
    if not skill_name:
        return {"status": "error", "message": "skill_name 不能为空。"}

    target_path = Path(file_path).expanduser() if file_path else _default_file_path(customer_name)
    _report(ctx, f"准备处理客户存档：{target_path.name}")

    try:
        archive, created = _load_archive(target_path, create_if_missing=create_if_missing)
    except FileNotFoundError:
        return {
            "status": "skipped",
            "message": f"存档不存在且 create_if_missing=false：{target_path}",
            "file_path": str(target_path),
        }
    except Exception as exc:
        return {
            "status": "error",
            "message": f"读取存档失败：{exc}",
            "file_path": str(target_path),
        }

    if not isinstance(archive, dict):
        return {
            "status": "error",
            "message": "存档内容不是合法 JSON object。",
            "file_path": str(target_path),
        }

    changed: List[str] = []
    skipped: List[str] = []

    archive = _merge_defaults(archive, copy.deepcopy(DEFAULT_TEMPLATE), "", changed)

    if _is_empty(_get_in(archive, "basic.customer_name")):
        _set_in(archive, "basic.customer_name", customer_name)
        changed.append("basic.customer_name")

    if _get_in(archive, "meta.archive_version") != "1.1":
        _set_in(archive, "meta.archive_version", "1.1")
        if "meta.archive_version" not in changed:
            changed.append("meta.archive_version")
    if _is_empty(_get_in(archive, "meta.created_at")):
        _set_in(archive, "meta.created_at", _today())
        if "meta.created_at" not in changed:
            changed.append("meta.created_at")

    _sync_decision_chain_mirror(archive, changed)
    _apply_history_pushes(archive, history_pushes or [], changed)
    _merge_patch(
        archive,
        patch or {},
        "",
        write_rules or {},
        array_merge_rules or [],
        changed,
        skipped,
    )
    _sync_decision_chain_mirror(archive, changed)

    _set_in(archive, "meta.updated_at", _today())
    _set_in(archive, "meta.updated_by_skill", skill_name)
    if "meta.updated_at" not in changed:
        changed.append("meta.updated_at")
    if "meta.updated_by_skill" not in changed:
        changed.append("meta.updated_by_skill")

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
    }
