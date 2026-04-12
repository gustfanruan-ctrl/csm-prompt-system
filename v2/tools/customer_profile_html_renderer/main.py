import json
import html
import re
from datetime import datetime

PRIMARY = "#0066FF"
PRIMARY_DARK = "#004ACC"
PRIMARY_LIGHT = "#F0F6FF"
TEXT = "#333333"
SUBTEXT = "#666666"
SUCCESS = "#22C55E"
WARNING = "#F59E0B"
DANGER = "#EF4444"
BG = "#F5F7FA"
CARD = "#FFFFFF"


def _safe_filename(name: str) -> str:
    name = (name or "客户档案").strip()
    name = re.sub(r'[\\/:*?"<>|]+', '_', name)
    name = re.sub(r'\s+', '_', name)
    return name[:80] or "客户档案"


def _today_compact() -> str:
    return datetime.utcnow().strftime("%Y%m%d")


def _today_date() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d")


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _coerce_payload(profile_payload):
    if isinstance(profile_payload, dict):
        return profile_payload
    if isinstance(profile_payload, str) and profile_payload.strip():
        return json.loads(profile_payload)
    return {}


def _tag_class(value: str) -> str:
    text = (value or "").strip()
    if any(k in text for k in ["🟢", "健康", "低风险", "稳定", "第一层"]):
        return "tag-green"
    if any(k in text for k in ["🟡", "关注", "中风险", "第二层"]):
        return "tag-yellow"
    if any(k in text for k in ["🔴", "预警", "高风险", "第三层"]):
        return "tag-red"
    return "tag-blue"


def _text_to_html(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return '<p class="muted">暂无内容</p>'

    blocks = []
    for chunk in re.split(r'\n\s*\n', text):
        chunk = chunk.strip()
        if not chunk:
            continue
        lines = [line.rstrip() for line in chunk.splitlines() if line.strip()]
        if lines and all(line.lstrip().startswith(("- ", "* ", "• ")) for line in lines):
            items = []
            for line in lines:
                clean_line = re.sub(r'^[\-\*•]\s+', '', line.strip())
                items.append(f"<li>{_escape(clean_line)}</li>")
            blocks.append(f"<ul>{''.join(items)}</ul>")
        else:
            paras = "<br>".join(_escape(line) for line in lines)
            blocks.append(f"<p>{paras}</p>")
    return "\n".join(blocks) if blocks else '<p class="muted">暂无内容</p>'


def _section_body(section: dict) -> str:
    if section.get("body_html"):
        return str(section.get("body_html"))
    if section.get("body_markdown"):
        return _text_to_html(str(section.get("body_markdown")))
    if section.get("body_text"):
        return _text_to_html(str(section.get("body_text")))
    if section.get("items") and isinstance(section.get("items"), list):
        items = "".join(f"<li>{_escape(x)}</li>" for x in section.get("items", []))
        return f"<ul>{items}</ul>"
    return '<p class="muted">暂无内容</p>'


def _render_metrics(metrics):
    metrics = metrics or []
    cards = []
    for metric in metrics:
        label = _escape(metric.get("label", "指标"))
        value = _escape(metric.get("value", "--"))
        hint = _escape(metric.get("hint", ""))
        cards.append(
            "<div class=\"metric-card\">"
            f"<div class=\"metric-label\">{label}</div>"
            f"<div class=\"metric-value\">{value}</div>"
            f"<div class=\"metric-hint\">{hint}</div>"
            "</div>"
        )
    if not cards:
        cards.append(
            '<div class="metric-card"><div class="metric-label">暂无指标</div><div class="metric-value">--</div><div class="metric-hint">请检查输入载荷</div></div>'
        )
    return "\n".join(cards)


def _render_sources(sources):
    if not sources:
        return '<li>本次未提供外部数据源明细</li>'
    lines = []
    for item in sources:
        if isinstance(item, str):
            lines.append(f"<li>{_escape(item)}</li>")
            continue
        name = _escape(item.get("name", "未知来源"))
        called_at = _escape(item.get("called_at", ""))
        as_of = _escape(item.get("as_of", ""))
        parts = []
        if called_at:
            parts.append(f"调用时间：{called_at}")
        if as_of:
            parts.append(f"数据截止：{as_of}")
        suffix = f"（{'；'.join(parts)}）" if parts else ""
        lines.append(f"<li><strong>{name}</strong>{suffix}</li>")
    return "\n".join(lines)


def _render_sections(sections):
    sections = sections or []
    html_parts = []
    for idx, section in enumerate(sections, start=1):
        title = _escape(section.get("title", f"模块 {idx}"))
        section_id = _escape(section.get("id", f"section-{idx}"))
        open_cls = " open" if section.get("default_open", False) else ""
        body = _section_body(section)
        html_parts.append(
            f'<section class="section-card{open_cls}" data-section-id="{section_id}">'
            '<button class="section-toggle" type="button">'
            f'<span class="section-title">{title}</span>'
            '<span class="section-arrow">▾</span>'
            '</button>'
            f'<div class="section-body">{body}</div>'
            '</section>'
        )
    if not html_parts:
        html_parts.append(
            '<section class="section-card open"><button class="section-toggle" type="button"><span class="section-title">暂无模块</span><span class="section-arrow">▾</span></button><div class="section-body"><p class="muted">请检查 sections 输入。</p></div></section>'
        )
    return "\n".join(html_parts)


def _build_html(customer_name: str, payload: dict, mode: str) -> str:
    header = payload.get("header", {}) or {}
    footer = payload.get("footer", {}) or {}
    meta = payload.get("meta", {}) or {}
    metrics = payload.get("metrics", []) or []
    sections = payload.get("sections", []) or []

    display_name = header.get("customer_name") or customer_name or "当前客户"
    customer_tier = header.get("customer_tier") or meta.get("customer_tier") or "未分层"
    health_level = header.get("health_level") or meta.get("health_level") or meta.get("crm_health_level") or "待评估"
    updated_at = header.get("updated_at") or meta.get("updated_at") or _today_date()
    subtitle = header.get("subtitle") or "客户跟踪分析档案"

    data_sources = footer.get("data_sources") or meta.get("data_sources") or []
    footer_note = footer.get("note") or "本档案由结构化分析结果自动渲染生成，用于稳定输出 HTML 交付物。"

    meta_block = {
        "mode": mode or "create",
        "customer_name": display_name,
        "customer_tier": meta.get("customer_tier", customer_tier),
        "consultant_inputs": meta.get("consultant_inputs", {}),
        "last_ext_data_date": meta.get("last_ext_data_date"),
        "ext_tools_called": meta.get("ext_tools_called", []),
        "company_tier": meta.get("company_tier"),
        "digital_maturity": meta.get("digital_maturity"),
        "updated_at": meta.get("updated_at", updated_at),
        "extra": meta.get("extra", {})
    }
    meta_json = json.dumps(meta_block, ensure_ascii=False, indent=2)
    meta_html = html.escape(meta_json)

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{_escape(display_name)} - 客户档案</title>
  <style>
    :root {{
      --primary: {PRIMARY};
      --primary-dark: {PRIMARY_DARK};
      --primary-light: {PRIMARY_LIGHT};
      --text: {TEXT};
      --subtext: {SUBTEXT};
      --success: {SUCCESS};
      --warning: {WARNING};
      --danger: {DANGER};
      --bg: {BG};
      --card: {CARD};
      --radius: 8px;
      --shadow: 0 4px 18px rgba(15, 23, 42, 0.06);
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.7; }}
    .page {{ max-width: 1200px; margin: 0 auto; padding: 24px; }}
    .hero {{ background: linear-gradient(135deg, var(--primary-dark), var(--primary)); color: #fff; border-radius: 16px; padding: 28px 32px; box-shadow: var(--shadow); }}
    .hero h1 {{ margin: 0 0 8px; font-size: 28px; line-height: 1.3; }}
    .hero-subtitle {{ font-size: 14px; opacity: 0.92; margin-bottom: 18px; }}
    .tags {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; }}
    .tag {{ display: inline-flex; align-items: center; padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 600; background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.22); }}
    .tag-blue {{ background: rgba(255,255,255,0.16); color: #fff; }}
    .tag-green {{ background: rgba(34,197,94,0.18); color: #EFFFF5; border-color: rgba(255,255,255,0.14); }}
    .tag-yellow {{ background: rgba(245,158,11,0.20); color: #FFF8E6; border-color: rgba(255,255,255,0.14); }}
    .tag-red {{ background: rgba(239,68,68,0.20); color: #FFF0F0; border-color: rgba(255,255,255,0.14); }}
    .updated-at {{ font-size: 13px; opacity: 0.88; }}
    .metrics {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin: 24px 0; }}
    .metric-card {{ background: var(--card); border-radius: 12px; padding: 18px; box-shadow: var(--shadow); min-height: 116px; }}
    .metric-label {{ color: var(--subtext); font-size: 13px; margin-bottom: 10px; }}
    .metric-value {{ color: var(--primary-dark); font-size: 30px; font-weight: 700; line-height: 1.2; margin-bottom: 8px; }}
    .metric-hint {{ color: var(--subtext); font-size: 12px; }}
    .section-card {{ background: var(--card); border-radius: 12px; box-shadow: var(--shadow); margin-bottom: 20px; overflow: hidden; }}
    .section-toggle {{ width: 100%; border: none; background: none; text-align: left; cursor: pointer; padding: 18px 20px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(15,23,42,0.06); }}
    .section-title {{ font-size: 16px; font-weight: 700; color: var(--text); }}
    .section-arrow {{ color: var(--subtext); transition: transform .2s ease; }}
    .section-body {{ padding: 20px; display: none; }}
    .section-card.open .section-body {{ display: block; }}
    .section-card.open .section-arrow {{ transform: rotate(180deg); }}
    .section-body h3, .section-body h4 {{ margin-top: 18px; color: var(--primary-dark); }}
    .section-body p {{ margin: 0 0 12px; }}
    .section-body ul {{ margin: 8px 0 12px 20px; padding: 0; }}
    .section-body li {{ margin-bottom: 6px; }}
    .section-body table {{ width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 13px; }}
    .section-body th, .section-body td {{ border: 1px solid #E5E7EB; padding: 10px; vertical-align: top; }}
    .section-body th {{ background: var(--primary-light); text-align: left; }}
    .muted {{ color: var(--subtext); }}
    .footer {{ background: var(--card); border-radius: 12px; box-shadow: var(--shadow); padding: 20px; margin-top: 24px; }}
    .footer h2 {{ font-size: 16px; margin: 0 0 12px; }}
    .footer p, .footer li {{ color: var(--subtext); }}
    @media (max-width: 960px) {{ .metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
    @media (max-width: 640px) {{ .page {{ padding: 16px; }} .hero {{ padding: 22px 18px; }} .hero h1 {{ font-size: 22px; }} .metrics {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="page">
    <header class="hero">
      <h1>{_escape(display_name)}</h1>
      <div class="hero-subtitle">{_escape(subtitle)}</div>
      <div class="tags">
        <span class="tag {_tag_class(customer_tier)}">{_escape(customer_tier)}</span>
        <span class="tag {_tag_class(health_level)}">{_escape(health_level)}</span>
      </div>
      <div class="updated-at">最后更新：{_escape(updated_at)}</div>
    </header>

    <section class="metrics">
      {_render_metrics(metrics)}
    </section>

    <main>
      {_render_sections(sections)}
    </main>

    <footer class="footer">
      <h2>数据来源说明</h2>
      <ul>
        {_render_sources(data_sources)}
      </ul>
      <p>{_escape(footer_note)}</p>
    </footer>
  </div>

  <script>
    document.querySelectorAll('.section-toggle').forEach(function(btn) {{
      btn.addEventListener('click', function() {{
        var section = btn.closest('.section-card');
        section.classList.toggle('open');
      }});
    }});
  </script>

  <script id="customer-profile-meta" type="application/json">{meta_html}</script>
  <!-- CUSTOMER_PROFILE_META_START
{meta_json}
CUSTOMER_PROFILE_META_END -->
</body>
</html>
'''


async def execute(ctx, customer_name="", profile_payload=None, file_name="", mode="create", **_kw):
    payload = _coerce_payload(profile_payload)
    header = payload.get("header", {}) or {}
    customer_name = customer_name or header.get("customer_name") or ""

    if not customer_name:
        return "缺少 customer_name，无法生成 HTML 客户档案。"

    metrics = payload.get("metrics", []) or []
    sections = payload.get("sections", []) or []

    await ctx.report_progress("正在校验渲染载荷...", 15)
    if not isinstance(metrics, list):
        return "profile_payload.metrics 必须为数组。"
    if not isinstance(sections, list):
        return "profile_payload.sections 必须为数组。"

    await ctx.report_progress("正在生成稳定版 HTML...", 55)
    html_content = _build_html(customer_name, payload, mode)

    output_name = (file_name or "").strip()
    if not output_name:
        output_name = f"客户档案_{_safe_filename(customer_name)}_{_today_compact()}.html"
    if not output_name.lower().endswith('.html'):
        output_name += '.html'

    saved_path = ctx.save_file(output_name, html_content)
    ctx.log.info(f"HTML customer profile saved: {saved_path}")

    await ctx.report_progress("HTML 客户档案已生成", 100)
    return (
        f"已生成稳定版 HTML 客户档案：`{saved_path}`\n"
        f"- 客户：{customer_name}\n"
        f"- 指标卡片数：{len(metrics)}\n"
        f"- 模块数：{len(sections)}\n"
        f"- 模式：{mode or 'create'}"
    )
