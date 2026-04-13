import csv
import io
import os
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None

try:
    from openpyxl import load_workbook  # type: ignore
except Exception:  # pragma: no cover
    load_workbook = None

try:
    import pandas as pd  # type: ignore
except Exception:  # pragma: no cover
    pd = None


FIELD_ALIASES = {
    "owner": ["负责人", "跟进人", "所有者", "owner", "负责人姓名", "销售负责人", "csm", "销售", "owner_name"],
    "track_date": ["跟踪日期", "联系日期", "日期", "跟进日期", "track_date", "created_at", "记录日期", "业务日期"],
    "company_name": ["公司名称", "客户名称", "客户", "企业名称", "company_name", "company", "account_name"],
    "contact": ["联系人", "客户联系人", "contact", "contact_name", "联系人姓名"],
    "action": ["商务行为", "行为", "跟进类型", "类型", "action", "activity_type", "互动类型"],
    "purpose": ["行为目的", "目的", "沟通目的", "purpose", "objective", "主题"],
    "note": ["商务备注", "备注", "内容", "沟通内容", "note", "memo", "description", "跟进内容"],
}

SYSTEM_OP_KEYWORDS = [
    "线索关联", "客户转移", "系统操作", "自动分配", "重新分配", "线索分配", "批量导入",
    "字段更新", "自动同步", "系统同步", "系统创建", "系统生成", "系统备注",
]
COLLECTION_KEYWORDS = [
    "催款", "催收", "回款", "付款提醒", "发票", "开票", "对账", "账款", "付款进度", "收款",
]
INVALID_CALL_KEYWORDS = [
    "静音", "未接通", "无人接听", "未接听", "关机", "空号", "无法接通", "拒接", "占线", "未拨通",
]
STATUS_ONLY_KEYWORDS = [
    "状态变更", "阶段变更", "更新状态", "修改状态", "线索状态", "商机状态", "阶段更新", "系统状态",
]

DEFAULT_OWNER_REGEX = r"^[A-Za-z][A-Za-z0-9._-]{0,30}\s*-\s*[\u4e00-\u9fff]{1,20}$"
DEFAULT_MAX_WARNING_ROWS = 50
LLM_READY_RECORD_FIELDS = ["row_no", "track_date", "owner", "company_name", "contact", "action", "purpose", "note"]


def _report(ctx, message: str, progress: Optional[int] = None) -> None:
    reporter = getattr(ctx, "report_progress", None)
    if callable(reporter):
        try:
            if progress is None:
                reporter(message)
            else:
                maybe_coro = reporter(message, progress)
                if hasattr(maybe_coro, "__await__"):
                    return
        except Exception:
            pass


def _now_date() -> date:
    return datetime.now(timezone.utc).date()


def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    return (next_month - date(year, month, 1)).days


def _subtract_months(base: date, months: int) -> date:
    year = base.year
    month = base.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(base.day, _days_in_month(year, month))
    return date(year, month, day)


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    if pd is not None:
        try:
            if pd.isna(value):
                return ""
        except Exception:
            pass
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _canonical_header(header: str) -> str:
    text = _safe_str(header)
    text = re.sub(r"\s+", "", text).lower()
    return text


def _resolve_field_map(headers: Iterable[str]) -> Dict[str, Optional[str]]:
    normalized = {header: _canonical_header(header) for header in headers if _safe_str(header)}
    result: Dict[str, Optional[str]] = {key: None for key in FIELD_ALIASES}
    for target, aliases in FIELD_ALIASES.items():
        alias_set = {_canonical_header(alias) for alias in aliases + [target]}
        for original, canonical in normalized.items():
            if canonical in alias_set:
                result[target] = original
                break
    return result


def _pick_value(raw: Dict[str, Any], target: str, field_map: Dict[str, Optional[str]]) -> Any:
    mapped_key = field_map.get(target)
    if mapped_key and mapped_key in raw:
        return raw.get(mapped_key)
    if target in raw:
        return raw.get(target)
    target_canonical = _canonical_header(target)
    for key, value in raw.items():
        if _canonical_header(key) == target_canonical:
            return value
    return None


def _parse_date(value: Any) -> Optional[date]:
    if value in (None, ""):
        return None
    if pd is not None:
        try:
            if pd.isna(value):
                return None
        except Exception:
            pass
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value > 20000:
            try:
                return (datetime(1899, 12, 30) + timedelta(days=float(value))).date()
            except Exception:
                pass

    text = _safe_str(value)
    if not text:
        return None

    text = text.replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
    text = re.sub(r"\s+", " ", text)

    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m",
        "%Y%m%d",
        "%Y%m%d %H:%M:%S",
        "%Y%m%d %H:%M",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except Exception:
            continue

    match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except Exception:
            return None

    if text.isdigit() and len(text) in (5, 6):
        try:
            serial = int(text)
            return (datetime(1899, 12, 30) + timedelta(days=serial)).date()
        except Exception:
            return None
    return None


def _match_customer(candidate: str, customer_name: str, match_mode: str) -> bool:
    candidate = _safe_str(candidate)
    customer_name = _safe_str(customer_name)
    if not customer_name:
        return True
    if not candidate:
        return False
    if match_mode == "exact":
        return candidate == customer_name
    return customer_name in candidate or candidate in customer_name


def _match_owner(owner: str, owner_regex: str, enforce_pattern: bool) -> bool:
    owner = _safe_str(owner)
    if not owner:
        return False
    if not enforce_pattern:
        return True
    return re.match(owner_regex, owner) is not None


def _contains_any(text: str, keywords: List[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def _drop_reason(record: Dict[str, str]) -> Optional[str]:
    combo = " ".join([
        record.get("action", ""),
        record.get("purpose", ""),
        record.get("note", ""),
    ])
    if _contains_any(combo, SYSTEM_OP_KEYWORDS):
        return "system_ops"
    if _contains_any(combo, COLLECTION_KEYWORDS):
        return "collection_records"
    if _contains_any(combo, INVALID_CALL_KEYWORDS):
        return "invalid_calls"
    if _contains_any(combo, STATUS_ONLY_KEYWORDS):
        return "status_only"
    return None


def _truncate(text: str, limit: int = 180) -> str:
    text = _safe_str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _compact_record(record: Dict[str, Any]) -> str:
    parts = [
        record.get("track_date") or "日期待确认",
        record.get("owner") or "负责人待确认",
        record.get("contact") or "联系人待确认",
        record.get("action") or "行为待确认",
        record.get("purpose") or "目的待确认",
        _truncate(record.get("note") or "", 120),
    ]
    return " | ".join(parts)


def _read_csv_bytes(data: bytes) -> List[Dict[str, Any]]:
    text = ""
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = data.decode(encoding)
            break
        except Exception:
            continue
    if not text:
        raise ValueError("CSV 解码失败，无法识别文件编码。")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]


def _read_excel_openpyxl(path: str, sheet_name: str = "") -> List[Dict[str, Any]]:
    if load_workbook is None:
        raise RuntimeError("openpyxl 不可用，无法读取 xlsx 文件。")
    workbook = load_workbook(path, read_only=True, data_only=True)
    ws = workbook[sheet_name] if sheet_name and sheet_name in workbook.sheetnames else workbook[workbook.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [_safe_str(cell) or f"column_{idx + 1}" for idx, cell in enumerate(rows[0])]
    result: List[Dict[str, Any]] = []
    for values in rows[1:]:
        row: Dict[str, Any] = {}
        for idx, header in enumerate(headers):
            row[header] = values[idx] if idx < len(values) else None
        result.append(row)
    return result


def _read_excel_pandas(path: str, sheet_name: str = "") -> List[Dict[str, Any]]:
    if pd is None:
        raise RuntimeError("pandas 不可用，无法读取 Excel 文件。")
    dataframe = pd.read_excel(path, sheet_name=sheet_name or 0)
    dataframe = dataframe.where(pd.notnull(dataframe), None)
    return dataframe.to_dict(orient="records")


def _download_to_temp(file_url: str) -> str:
    if requests is None:
        raise RuntimeError("requests 不可用，无法下载文件 URL。")
    response = requests.get(file_url, timeout=60)
    response.raise_for_status()
    suffix = os.path.splitext(urlparse(file_url).path)[1] or ".bin"
    fd, path = tempfile.mkstemp(prefix="crm_excel_pre_", suffix=suffix)
    with os.fdopen(fd, "wb") as handle:
        handle.write(response.content)
    return path


def _load_rows(
    file_path: str = "",
    file_url: str = "",
    sheet_name: str = "",
    raw_rows: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    meta = {"source": None, "resolved_path": None, "sheet_name": sheet_name or None}
    if raw_rows:
        meta["source"] = "raw_rows"
        return [dict(item) for item in raw_rows if isinstance(item, dict)], meta

    local_path = (file_path or "").strip()
    temp_path = None
    if not local_path and file_url:
        temp_path = _download_to_temp(file_url)
        local_path = temp_path
        meta["source"] = "file_url"
    elif local_path:
        meta["source"] = "file_path"

    if not local_path:
        raise ValueError("缺少输入：请提供 file_path、file_url 或 raw_rows。")
    if not os.path.exists(local_path):
        raise FileNotFoundError(f"文件不存在：{local_path}")

    meta["resolved_path"] = local_path
    meta["source_file_name"] = Path(local_path).name
    ext = os.path.splitext(local_path)[1].lower()
    if ext in (".csv", ".txt"):
        with open(local_path, "rb") as handle:
            rows = _read_csv_bytes(handle.read())
    elif ext in (".xlsx", ".xlsm", ".xltx", ".xltm"):
        rows = _read_excel_openpyxl(local_path, sheet_name=sheet_name)
    elif ext == ".xls":
        rows = _read_excel_pandas(local_path, sheet_name=sheet_name)
    else:
        try:
            rows = _read_excel_pandas(local_path, sheet_name=sheet_name)
        except Exception:
            with open(local_path, "rb") as handle:
                rows = _read_csv_bytes(handle.read())

    if temp_path:
        try:
            os.remove(temp_path)
        except Exception:
            pass
    return rows, meta


def _serialize_record(record: Dict[str, Any]) -> Dict[str, Any]:
    return {key: record.get(key, "") for key in LLM_READY_RECORD_FIELDS}


async def execute(
    ctx,
    customer_name: str = "",
    file_path: str = "",
    file_url: str = "",
    raw_rows: Optional[List[Dict[str, Any]]] = None,
    sheet_name: str = "",
    months_back: int = 24,
    match_mode: str = "contains",
    enforce_owner_pattern: bool = True,
    owner_regex: str = DEFAULT_OWNER_REGEX,
    include_records: bool = True,
    max_records: int = 500,
    sort_order: str = "desc",
):
    customer_name = _safe_str(customer_name)
    months_back = max(1, min(int(months_back or 24), 60))
    max_records = max(1, min(int(max_records or 500), 2000))
    match_mode = "exact" if _safe_str(match_mode).lower() == "exact" else "contains"
    sort_order = "asc" if _safe_str(sort_order).lower() == "asc" else "desc"

    _report(ctx, "开始读取并预清洗 CRM Excel/CSV", 10)
    rows, source_meta = _load_rows(file_path=file_path, file_url=file_url, sheet_name=sheet_name, raw_rows=raw_rows)
    raw_row_count = len(rows)

    if raw_row_count == 0:
        return {
            "status": "empty",
            "message": "文件中未读取到任何数据行。",
            "customer_name": customer_name,
            "raw_row_count": 0,
            "valid_row_count": 0,
            "records": [],
            "compact_records": [],
            "source_meta": source_meta,
        }

    _report(ctx, "正在识别表头并标准化字段", 30)
    headers = set()
    for row in rows[:50]:
        headers.update([key for key in row.keys() if _safe_str(key)])
    field_map = _resolve_field_map(headers)
    missing_required_fields = [key for key in ("owner", "track_date", "company_name") if not field_map.get(key)]

    today = _now_date()
    window_start = _subtract_months(today, months_back)
    dropped_counts = {
        "owner_mismatch": 0,
        "customer_mismatch": 0,
        "date_out_of_range": 0,
        "missing_track_date": 0,
        "system_ops": 0,
        "collection_records": 0,
        "invalid_calls": 0,
        "status_only": 0,
    }

    normalized_records: List[Dict[str, Any]] = []
    unresolved_rows: List[int] = []

    for idx, raw in enumerate(rows, start=2):
        record = {
            "row_no": idx,
            "owner": _safe_str(_pick_value(raw, "owner", field_map)),
            "track_date": None,
            "company_name": _safe_str(_pick_value(raw, "company_name", field_map)),
            "contact": _safe_str(_pick_value(raw, "contact", field_map)),
            "action": _safe_str(_pick_value(raw, "action", field_map)),
            "purpose": _safe_str(_pick_value(raw, "purpose", field_map)),
            "note": _safe_str(_pick_value(raw, "note", field_map)),
        }

        parsed_date = _parse_date(_pick_value(raw, "track_date", field_map))
        if not parsed_date:
            dropped_counts["missing_track_date"] += 1
            unresolved_rows.append(idx)
            continue
        record["track_date"] = parsed_date.isoformat()

        if parsed_date < window_start or parsed_date > today:
            dropped_counts["date_out_of_range"] += 1
            continue
        if customer_name and not _match_customer(record["company_name"], customer_name, match_mode):
            dropped_counts["customer_mismatch"] += 1
            continue
        if not _match_owner(record["owner"], owner_regex, enforce_owner_pattern):
            dropped_counts["owner_mismatch"] += 1
            continue

        reason = _drop_reason(record)
        if reason:
            dropped_counts[reason] += 1
            continue

        normalized_records.append(record)

    normalized_records.sort(key=lambda item: item.get("track_date") or "", reverse=(sort_order != "asc"))
    total_valid = len(normalized_records)
    llm_ready_records = [_serialize_record(item) for item in normalized_records]
    returned_records = llm_ready_records[:max_records] if include_records else []
    compact_records = [_compact_record(item) for item in returned_records] if include_records else []

    _report(ctx, "CRM Excel/CSV 预清洗完成", 100)
    return {
        "status": "ok",
        "message": f"已完成 CRM Excel/CSV 预清洗：原始 {raw_row_count} 行，保留 {total_valid} 行有效记录，默认时间窗口为最近 {months_back} 个月。",
        "customer_name": customer_name,
        "window": {
            "months_back": months_back,
            "start_date": window_start.isoformat(),
            "end_date": today.isoformat(),
        },
        "source_meta": source_meta,
        "raw_row_count": raw_row_count,
        "valid_row_count": total_valid,
        "returned_record_count": len(returned_records),
        "truncated": total_valid > len(returned_records),
        "dropped_counts": dropped_counts,
        "normalized_fields": field_map,
        "records": returned_records,
        "compact_records": compact_records,
        "rules_applied": {
            "owner_pattern": owner_regex if enforce_owner_pattern else "disabled",
            "match_mode": match_mode,
            "dropped_record_rules": [
                "系统操作类（线索关联、客户转移等）",
                "催款/回款类记录",
                "无效通话（静音、未接通、无人接听等）",
                "纯状态变更类记录",
            ],
            "llm_consumption_rule": "下游 AI 只应读取本工具输出的 records 或 compact_records；这些记录已被限制在最近 24 个月默认窗口内，并完成基础清洗，不应再次回读原始 Excel/CSV。",
            "skill_boundary": "本工具只做读取、字段映射、24个月窗口过滤和无效记录清洗，不做备注内历史时间拆分、人物角色推断、关系判断或客户分层。",
        },
        "warnings": {
            "missing_required_fields": missing_required_fields,
            "missing_track_date_rows": unresolved_rows[:DEFAULT_MAX_WARNING_ROWS],
            "missing_track_date_rows_truncated": len(unresolved_rows) > DEFAULT_MAX_WARNING_ROWS,
        },
    }
