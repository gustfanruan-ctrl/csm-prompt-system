import copy
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SAFE_RE = re.compile(r'[\\/:*?"<>|]+')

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


def _load_archive(path: Path, create_if_missing: bool) -> (Dict[str, Any], bool):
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
    return best_rule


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

        if isinstance(incoming, dict):
            if rule == "write_if_null" and not _is_empty(existing):
                skipped.append(path)
                continue
            if not isinstance(existing, dict):
                target[key] = {}
                existing = target[key]
            _merge_patch(existing, incoming, path, write_rules, array_rules, changed, skipped)
            continue

        if isinstance(incoming, list):
            if rule == "write_if_null" and not _is_empty(existing):
                skipped.append(path)
                continue
            merged = _merge_array(existing, incoming, path, array_rules)
            if existing != merged:
                target[key] = merged
                changed.append(path)
            continue

        if rule == "write_if_null" and not _is_empty(existing):
            skipped.append(path)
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


def _validate_archive(archive: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    customer_name = _get_in(archive, "basic.customer_name")
    if not isinstance(customer_name, str) or not customer_name.strip():
        errors.append("basic.customer_name 不能为空")
    _validate_dates(archive, "", errors)
    _validate_history_lengths(archive, errors)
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

    changed: List[str] = []
    skipped: List[str] = []

    if _is_empty(_get_in(archive, "basic.customer_name")):
        _set_in(archive, "basic.customer_name", customer_name)
        changed.append("basic.customer_name")

    if _is_empty(_get_in(archive, "meta.archive_version")):
        _set_in(archive, "meta.archive_version", "1.1")
        changed.append("meta.archive_version")
    if created and _is_empty(_get_in(archive, "meta.created_at")):
        _set_in(archive, "meta.created_at", _today())
        changed.append("meta.created_at")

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
