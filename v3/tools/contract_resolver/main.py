import json
import re
from typing import Any, Dict, List, Optional


def _report(ctx, message: str) -> None:
    reporter = getattr(ctx, "report_progress", None)
    if callable(reporter):
        try:
            reporter(message)
        except Exception:
            pass


def _first(data: Dict[str, Any], keys: List[str], default=None):
    for key in keys:
        if key in data and data.get(key) not in (None, "", []):
            return data.get(key)
    return default


def _stringify(value: Any) -> Optional[str]:
    if value in (None, ""):
        return None
    if isinstance(value, (list, tuple)):
        clean = [str(v).strip() for v in value if str(v).strip()]
        return " / ".join(clean) if clean else None
    return str(value).strip()


def _extract_contracts(raw_result: Any) -> List[Dict[str, Any]]:
    if isinstance(raw_result, list):
        return [item for item in raw_result if isinstance(item, dict)]
    if not isinstance(raw_result, dict):
        return []

    candidates = [
        raw_result.get("contracts"),
        raw_result.get("data"),
        raw_result.get("items"),
        raw_result.get("rows"),
        raw_result.get("list"),
        raw_result.get("result"),
    ]
    for candidate in candidates:
        if isinstance(candidate, list):
            return [item for item in candidate if isinstance(item, dict)]
        if isinstance(candidate, dict):
            nested = _extract_contracts(candidate)
            if nested:
                return nested
    return []


def _normalize_contract(raw: Dict[str, Any], index: int, include_sign_date: bool) -> Dict[str, Any]:
    product_line = _stringify(
        _first(raw, [
            "product_line", "product_lines", "products", "product", "产品线", "合同产品线", "当前产品组合", "current_products"
        ])
    )
    contract_amount = _stringify(
        _first(raw, [
            "contract_amount", "amount", "金额", "合同金额", "sign_amount", "total_amount"
        ])
    )
    expiry_date = _stringify(
        _first(raw, [
            "contract_expiry", "expiry_date", "expire_date", "end_date", "到期日期", "合同到期时间", "合同到期日期"
        ])
    )
    sign_date = _stringify(
        _first(raw, [
            "contract_sign_date", "sign_date", "start_date", "签订日期", "合同签订日期"
        ])
    )
    contract_id = _stringify(
        _first(raw, ["contract_id", "id", "编号", "合同编号", "合同ID"])
    )
    status = _stringify(_first(raw, ["status", "合同状态", "state"]))

    normalized = {
        "index": index,
        "contract_id": contract_id,
        "product_line": product_line,
        "contract_amount": contract_amount,
        "contract_expiry": expiry_date,
        "status": status,
        "raw": raw,
    }
    if include_sign_date:
        normalized["contract_sign_date"] = sign_date
    return normalized


def _markdown_table(contracts: List[Dict[str, Any]], include_sign_date: bool) -> str:
    headers = ["序号", "产品线", "合同金额"]
    if include_sign_date:
        headers.append("签订日期")
    headers.append("到期日期")

    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for item in contracts:
        row = [
            str(item.get("index", "")),
            item.get("product_line") or "待补充",
            item.get("contract_amount") or "待补充",
        ]
        if include_sign_date:
            row.append(item.get("contract_sign_date") or "待补充")
        row.append(item.get("contract_expiry") or "待补充")
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _session_updates(contract: Dict[str, Any], include_sign_date: bool) -> Dict[str, Any]:
    updates = {
        "合同金额": contract.get("contract_amount"),
        "合同到期时间": contract.get("contract_expiry"),
        "当前产品组合": contract.get("product_line"),
    }
    if include_sign_date:
        updates["合同签订日期"] = contract.get("contract_sign_date")
    return {k: v for k, v in updates.items() if v not in (None, "")}


def _tool_result(status: str, message: str, **extra) -> Dict[str, Any]:
    defaults = {
        "single": {
            "error_code": None,
            "retryable": False,
            "fallback_action": "continue",
            "user_message_template": "已自动选定唯一有效合同，可直接继续。",
        },
        "multiple": {
            "error_code": None,
            "retryable": False,
            "fallback_action": "ask_user_select_contract",
            "user_message_template": "检测到多份合同，请先选择后再继续。",
        },
        "none": {
            "error_code": "CONTRACT_NOT_FOUND",
            "retryable": True,
            "fallback_action": "ask_user_supply_contract_info",
            "user_message_template": "未查询到合同记录，请补充关键合同信息后继续。",
        },
        "error": {
            "error_code": "CONTRACT_RESOLVER_INPUT_ERROR",
            "retryable": False,
            "fallback_action": "stop_and_fix_input",
            "user_message_template": "合同预选解析器入参异常，请修正后重试。",
        },
    }
    result = {"status": status, "message": message}
    result.update(defaults.get(status, {}))
    result.update(extra)
    return result


async def execute(
    ctx,
    customer_name: str,
    purpose: str = "当前分析",
    contracts: Optional[List[Dict[str, Any]]] = None,
    crm_query_payload: Optional[Dict[str, Any]] = None,
    include_sign_date: bool = False,
    no_contract_prompt: str = "",
):
    customer_name = (customer_name or "").strip()
    if not customer_name:
        return _tool_result("error", "customer_name 不能为空。")

    _report(ctx, f"开始处理 {customer_name} 的合同预选")

    raw_contracts = contracts or []
    crm_meta: Dict[str, Any] = {"queried": False, "query_error": None}

    if not raw_contracts:
        payload = dict(crm_query_payload or {})
        if not payload:
            payload = {"customer_name": customer_name}
        call_tool = getattr(ctx, "call_tool", None)
        if callable(call_tool):
            try:
                _report(ctx, "尝试调用 CRM 获取合同列表")
                crm_result = await call_tool("fanfine_crm_customer_sys", **payload)
                raw_contracts = _extract_contracts(crm_result)
                crm_meta["queried"] = True
            except Exception as exc:
                crm_meta["queried"] = True
                crm_meta["query_error"] = str(exc)
                raw_contracts = []

    normalized = [
        _normalize_contract(item, idx + 1, include_sign_date)
        for idx, item in enumerate(raw_contracts)
    ]

    if len(normalized) == 1:
        selected = normalized[0]
        result = _tool_result(
            "single",
            f"已自动选定 {customer_name} 的唯一有效合同，可直接进入{purpose}。",
            customer_name=customer_name,
            purpose=purpose,
            contracts=normalized,
            selected_contract=selected,
            selected_index=1,
            session_updates=_session_updates(selected, include_sign_date),
            crm_meta=crm_meta,
        )
        return result

    if len(normalized) >= 2:
        table = _markdown_table(normalized, include_sign_date)
        prompt = (
            f"检测到 {customer_name} 名下存在多份合同，请选择本次{purpose}对应的合同：\n"
            f"{table}\n"
            f"请输入序号确认。"
        )
        return _tool_result(
            "multiple",
            prompt,
            customer_name=customer_name,
            purpose=purpose,
            candidate_count=len(normalized),
            contracts=normalized,
            selection_prompt=prompt,
            selection_table=table,
            crm_meta=crm_meta,
        )

    fallback = no_contract_prompt.strip() or "未查询到合同记录，请手动补充关键合同信息后继续。"
    if include_sign_date:
        fallback = fallback.replace("关键合同信息", "合同金额、签订日期、到期时间等关键合同信息")
    return _tool_result(
        "none",
        fallback,
        customer_name=customer_name,
        purpose=purpose,
        contracts=[],
        session_updates={},
        crm_meta=crm_meta,
    )
