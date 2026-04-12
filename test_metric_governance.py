#!/usr/bin/env python3
"""Regression tests for Metric Governance Layer + SKILL-SYNTHESIS fields."""
import asyncio, copy, json, sys, tempfile, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "v2" / "tools" / "archive_writer"))
import importlib
main = importlib.import_module("main")

class FakeCtx:
    def report_progress(self, msg): pass

ctx = FakeCtx()

async def run_test(name, fn):
    try:
        await fn()
        print(f"  [OK] {name}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        import traceback; traceback.print_exc()
        return False

# ─── Helper ───
def tmp_dir():
    return tempfile.mkdtemp()

# ─── Tests ───

async def test_basic_write_with_governance():
    """Basic write should succeed and populate metric_runtime."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    r = await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 75, "health_level": "🟡黄色预警", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "written", f"Expected written, got {r['status']}: {r}"
    data = json.loads(Path(fp).read_text("utf-8"))
    runtime = data.get("meta", {}).get("metric_runtime", {}).get("health_assessment", {})
    assert runtime.get("source") == "SKILL-07", f"Expected SKILL-07 source, got {runtime}"
    assert runtime.get("priority") == 90
    assert runtime.get("last_written_at") is not None
    assert runtime.get("expires_at") is not None

async def test_priority_skip():
    """Low priority skill should be skipped when higher priority value exists and not expired."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    # First write with SKILL-07 (priority 90)
    await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 80, "health_level": "🟢绿色安全", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # Try to write with a skill that has no registered priority (priority 0)
    r = await main.execute(ctx, "测试客户", "SKILL-99",
        patch={"scores": {"health_total": 30, "health_level": "🔴红色危险", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "written", f"Expected written (other fields may still write), got {r['status']}"
    assert len(r.get("governance_skipped", [])) > 0, "Expected governance_skipped to be non-empty"
    # Verify health_total was NOT overwritten
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["health_total"] == 80, f"Expected 80, got {data['scores']['health_total']}"

async def test_user_manual_always_writes():
    """User manual adjustments should always succeed regardless of existing priority."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    # First write with SKILL-07 (priority 90)
    await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 80, "health_level": "🟢绿色安全", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # User manual override
    r = await main.execute(ctx, "测试客户", "user_manual",
        patch={"scores": {"health_total": 55, "health_level": "🟡黄色预警", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "written"
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["health_total"] == 55
    runtime = data["meta"]["metric_runtime"]["health_assessment"]
    assert runtime["source_type"] == "user_manual"
    assert runtime["priority"] == 100
    assert runtime["manual_override"] is True

async def test_stale_confirmation_required():
    """Expired metric with different value should require confirmation."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    # First write
    await main.execute(ctx, "测试客户", "SKILL-01",
        patch={"scores": {"risk_level": "🟢低风险", "risk_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # Manually expire the metric
    data = json.loads(Path(fp).read_text("utf-8"))
    data["meta"]["metric_runtime"]["risk_assessment"]["last_written_at"] = "2026-02-01"
    data["meta"]["metric_runtime"]["risk_assessment"]["expires_at"] = "2026-03-03"
    Path(fp).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    # Try to write different value
    r = await main.execute(ctx, "测试客户", "SKILL-01",
        patch={"scores": {"risk_level": "🔴严重风险", "risk_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "confirmation_required", f"Expected confirmation_required, got {r['status']}"
    assert len(r.get("governance_pending_confirmation", [])) > 0

async def test_stale_confirmation_then_write():
    """After user confirms, stale metric should be written."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    # First write
    await main.execute(ctx, "测试客户", "SKILL-01",
        patch={"scores": {"risk_level": "🟢低风险", "risk_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # Expire
    data = json.loads(Path(fp).read_text("utf-8"))
    data["meta"]["metric_runtime"]["risk_assessment"]["last_written_at"] = "2026-02-01"
    data["meta"]["metric_runtime"]["risk_assessment"]["expires_at"] = "2026-03-03"
    Path(fp).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    # Write with confirmation
    r = await main.execute(ctx, "测试客户", "SKILL-01",
        patch={"scores": {"risk_level": "🔴严重风险", "risk_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp,
        confirm_stale_metrics=["risk_assessment"])
    assert r["status"] == "written", f"Expected written, got {r['status']}"
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["risk_level"] == "🔴严重风险"

async def test_overall_health_exclusive():
    """Only SKILL-SYNTHESIS should be able to write overall_health fields."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    # First create archive
    await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 80, "health_level": "🟢绿色安全", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # Try to write overall_health with wrong skill
    r = await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"overall_health_index": 70, "overall_health_level": "🟡综合关注"}},
        write_rules={"scores": "write"},
        file_path=fp)
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["overall_health_index"] is None, \
        f"overall_health_index should be None, got {data['scores']['overall_health_index']}"
    assert len(r.get("governance_skipped", [])) > 0

async def test_overall_health_synthesis_writes():
    """SKILL-SYNTHESIS should be able to write overall_health fields."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 80, "health_level": "🟢绿色安全", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    r = await main.execute(ctx, "测试客户", "SKILL-SYNTHESIS",
        patch={"scores": {
            "overall_health_index": 72,
            "overall_health_level": "🟡综合关注",
            "overall_health_coverage": "5/7",
            "overall_health_assessed_at": "2026-04-12",
            "overall_health_breakdown": {"health": 80, "risk": 50},
        }},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "written", f"Expected written, got {r['status']}"
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["overall_health_index"] == 72
    assert data["scores"]["overall_health_level"] == "🟡综合关注"

async def test_enum_validation_overall_health():
    """Enum validation should work for overall_health_level."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 80, "health_level": "🟢绿色安全", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    r = await main.execute(ctx, "测试客户", "SKILL-SYNTHESIS",
        patch={"scores": {"overall_health_index": 72, "overall_health_level": "INVALID"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "validation_failed"

async def test_numeric_validation_overall_health():
    """Numeric validation should work for overall_health_index."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"health_total": 80, "health_level": "🟢绿色安全", "health_scored_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    r = await main.execute(ctx, "测试客户", "SKILL-SYNTHESIS",
        patch={"scores": {"overall_health_index": 150, "overall_health_level": "🟢综合健康"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "validation_failed"

async def test_template_v12():
    """Template should be v1.2 with new fields."""
    tpl = json.loads((ROOT / "files" / "clients" / "_template.json").read_text("utf-8"))
    assert tpl["meta"]["archive_version"] == "1.2"
    assert "metric_runtime" in tpl["meta"]
    assert "metric_policy_overrides" in tpl["meta"]
    assert "overall_health_index" in tpl["scores"]
    assert "overall_health_scores" in tpl["history"]

async def test_same_priority_skip():
    """Same priority should also be skipped (≤ current)."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    await main.execute(ctx, "测试客户", "SKILL-01",
        patch={"scores": {"risk_level": "🟢低风险", "risk_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    r = await main.execute(ctx, "测试客户", "SKILL-01",
        patch={"scores": {"risk_level": "🔴严重风险", "risk_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # Same skill same priority → skip
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["risk_level"] == "🟢低风险", "Same priority should skip"

async def test_higher_priority_overwrites():
    """Higher priority skill should overwrite lower priority value."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    # SKILL-03 writes digital_maturity with priority 60
    await main.execute(ctx, "测试客户", "SKILL-03",
        patch={"scores": {"digital_maturity": "L2单元级", "bi_stage": "阶段01"}},
        write_rules={"scores.digital_maturity": "write", "scores.bi_stage": "write_if_null"},
        file_path=fp)
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["digital_maturity"] == "L2单元级"
    # SKILL-07 writes with priority 80 → should overwrite
    r = await main.execute(ctx, "测试客户", "SKILL-07",
        patch={"scores": {"digital_maturity": "L3流程级"}},
        write_rules={"scores.digital_maturity": "write"},
        file_path=fp)
    assert r["status"] == "written"
    data = json.loads(Path(fp).read_text("utf-8"))
    assert data["scores"]["digital_maturity"] == "L3流程级", f"Expected L3, got {data['scores']['digital_maturity']}"

async def test_stale_same_value_refreshes():
    """Expired metric with same value should just refresh timestamp."""
    d = tmp_dir()
    fp = os.path.join(d, "test.json")
    await main.execute(ctx, "测试客户", "SKILL-04",
        patch={"scores": {"upsell_maturity_score": 7, "upsell_maturity_level": "🟡基本成熟", "upsell_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    # Expire
    data = json.loads(Path(fp).read_text("utf-8"))
    data["meta"]["metric_runtime"]["upsell_assessment"]["last_written_at"] = "2026-02-01"
    data["meta"]["metric_runtime"]["upsell_assessment"]["expires_at"] = "2026-03-03"
    Path(fp).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    # Write same value
    r = await main.execute(ctx, "测试客户", "SKILL-04",
        patch={"scores": {"upsell_maturity_score": 7, "upsell_maturity_level": "🟡基本成熟", "upsell_assessed_at": "2026-04-12"}},
        write_rules={"scores": "write"},
        file_path=fp)
    assert r["status"] == "written", f"Same value should refresh, got {r['status']}"

# ─── Runner ───
async def main_runner():
    tests = [
        ("basic_write_with_governance", test_basic_write_with_governance),
        ("priority_skip", test_priority_skip),
        ("user_manual_always_writes", test_user_manual_always_writes),
        ("stale_confirmation_required", test_stale_confirmation_required),
        ("stale_confirmation_then_write", test_stale_confirmation_then_write),
        ("overall_health_exclusive", test_overall_health_exclusive),
        ("overall_health_synthesis_writes", test_overall_health_synthesis_writes),
        ("enum_validation_overall_health", test_enum_validation_overall_health),
        ("numeric_validation_overall_health", test_numeric_validation_overall_health),
        ("template_v12", test_template_v12),
        ("same_priority_skip", test_same_priority_skip),
        ("higher_priority_overwrites", test_higher_priority_overwrites),
        ("stale_same_value_refreshes", test_stale_same_value_refreshes),
    ]
    print("Running metric governance regression tests...\n")
    results = []
    for name, fn in tests:
        results.append(await run_test(name, fn))
    passed = sum(results)
    total = len(results)
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed")
    if passed < total:
        sys.exit(1)
    else:
        print("All tests passed! ✅")

if __name__ == "__main__":
    asyncio.run(main_runner())
