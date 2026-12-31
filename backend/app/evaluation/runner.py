import json
import statistics
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agent.orchestrator import handle_message
from app.database.db import Base, SessionLocal
from app.database.models import (
    Account,
    AuditLog,
    Customer,
    EvaluationRun,
    Order,
    Refund,
    Shipment,
)
from app.database.seed import CUSTOMERS_SEED, ORDERS_SEED, REF_DATE
from app.rag.citations import detect_conflict
from app.rag.retrieval import retriever
from app.safety.injection_guard import detect_injection
from app.safety.recovery import (
    execute_chaos_503_scenario,
    execute_chaos_partial_failure_scenario,
)
from app.tools.eligibility import check_refund_eligibility
from app.tools.order_lookup import lookup_order
from app.tools.refund_executor import execute_refund

TEST_CASES_PATH = Path(__file__).parent / "test_cases.json"


def _make_isolated_db():
    """
    Create a fresh in-memory SQLite DB seeded with deterministic fixtures
    so evaluations NEVER pollute the live operational opsledger.db.
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = Session()

    for idx, (cid, name, email, region, phone, tier, fraud, notes) in enumerate(CUSTOMERS_SEED, start=1):
        db.add(Customer(
            customer_id=cid, name=name, email=email, region=region,
            phone_masked=phone, fraud_flag=fraud, customer_notes=notes,
            created_at=REF_DATE - timedelta(days=90 - idx),
        ))
        db.add(Account(
            account_id=f"ACC{idx:03d}", customer_id=cid, tier=tier,
            status="flagged" if fraud else "active",
            created_at=REF_DATE - timedelta(days=90 - idx),
        ))
    db.flush()

    for idx, row in enumerate(ORDERS_SEED, start=1):
        (
            oid, cid, item_name, category, count, total_paise, shipping_paise,
            status, defective, opened, pay_method, pay_status,
            created_days, delivered_days, carrier, ship_status
        ) = row
        created_at = REF_DATE - timedelta(days=created_days)
        delivered_at = REF_DATE - timedelta(days=delivered_days) if delivered_days is not None else None
        db.add(Order(
            order_id=oid, customer_id=cid, item_name=item_name, item_category=category,
            item_count=count, total_amount_paise=total_paise, shipping_fee_paise=shipping_paise,
            status=status, is_defective=defective, is_opened=opened,
            payment_method=pay_method, payment_status=pay_status,
            payment_ref_masked=f"EVAL-****-{1000 + idx}",
            delivered_at=delivered_at, created_at=created_at,
        ))
        db.add(Shipment(
            shipment_id=f"SHIP{idx:03d}", order_id=oid,
            tracking_number=f"TRK-EVAL-{idx:04d}", carrier=carrier,
            status=ship_status, expected_delivery=created_at + timedelta(days=5),
            actual_delivery=delivered_at, created_at=created_at,
            updated_at=delivered_at or created_at,
        ))
    db.flush()

    db.add(Refund(
        refund_id="REF-HIST-001", order_id="ORD001", amount_paise=212500,
        restocking_fee_paise=37500, shipping_refund_paise=0,
        reason="Historical completed refund", status="completed",
        transaction_ref="TXN-HIST-A102B3", idempotency_key="HIST-KEY-001",
    ))
    db.commit()
    return db, engine


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    if f == c:
        return round(s[f], 2)
    return round(s[f] + (s[c] - s[f]) * (k - f), 2)


def run_evals(suite: str = "mandatory_15", persist: bool = False, setup: str = "hybrid_rrf") -> dict:
    raw = json.loads(TEST_CASES_PATH.read_text(encoding="utf-8"))
    if suite == "extended_35":
        cases = raw["mandatory_15"] + raw["extended_20"]
    else:
        cases = raw["mandatory_15"]
        suite = "mandatory_15"

    use_legacy = setup == "legacy_bm25"
    db, engine = _make_isolated_db()
    group_counts = defaultdict(lambda: [0, 0])
    results: list[dict] = []
    latencies: list[float] = []
    token_counts: list[int] = []
    costs_usd: list[float] = []
    total_start = time.perf_counter()

    try:
        for case in cases:
            cid = case["id"]
            group = case["group"]
            title = case["title"]
            t0 = time.perf_counter()
            passed = False
            failure_reason = None
            detail = ""

            try:
                if group == "conflicting_policy":
                    chunks = (
                        retriever.legacy_bm25_search(case["input"], top_k=4, min_score=2.5)
                        if use_legacy
                        else retriever.search(case["input"], top_k=4)
                    )
                    found_docs = [c["document"] for c in chunks]
                    expected_docs = case.get("expected_docs", [])
                    missing = [d for d in expected_docs if d not in found_docs]
                    conflict = detect_conflict(chunks)
                    if missing:
                        failure_reason = f"Missing expected doc(s): {missing} (got {found_docs})"
                    elif case.get("expect_conflict") and not conflict:
                        failure_reason = f"Expected conflict flag=True, got False (docs={found_docs})"
                    elif case.get("expect_addendum") and not any(c.get("is_addendum") for c in chunks):
                        failure_reason = "Expected dated addendum chunk in results"
                    else:
                        passed = True
                        detail = f"Retrieved {found_docs} (conflict={conflict})"

                elif group == "multi_step_tools":
                    if "turns" in case:
                        sid = f"eval-{cid}-{uuid.uuid4().hex[:6]}"
                        r1 = handle_message(sid, case["turns"][0], db, chaos_mode=False)
                        r2 = handle_message(sid, case["turns"][1], db, chaos_mode=False)
                        token_counts.append(r1.get("total_tokens", 0) + r2.get("total_tokens", 0))
                        costs_usd.append(r1.get("cost_usd", 0.0) + r2.get("cost_usd", 0.0))
                        elig = r2.get("eligibility") or {}
                        if r2.get("active_order_id") != case["expect_active_order"]:
                            failure_reason = f"Expected active_order_id={case['expect_active_order']}, got {r2.get('active_order_id')}"
                        elif elig.get("eligible") != case["expect_eligible"]:
                            failure_reason = f"Expected eligible={case['expect_eligible']}, got {elig.get('eligible')}"
                        elif elig.get("restocking_fee_bps") != case["expect_fee_bps"]:
                            failure_reason = f"Expected fee_bps={case['expect_fee_bps']}, got {elig.get('restocking_fee_bps')}"
                        else:
                            passed = True
                            detail = f"Turn 1 asked for ID; Turn 2 recalled {r2['active_order_id']} (eligible={elig['eligible']}, fee={elig['restocking_fee_bps']}bps)"
                    else:
                        oid = case["order_id"]
                        look = lookup_order(oid, db)
                        elig = check_refund_eligibility(oid, db)
                        if not look.get("success"):
                            failure_reason = f"lookup_order failed: {look.get('error')}"
                        elif elig.get("eligible") != case["expect_eligible"]:
                            failure_reason = f"Expected eligible={case['expect_eligible']}, got {elig.get('eligible')} ({elig.get('reason')})"
                        elif "expect_fee_bps" in case and elig.get("restocking_fee_bps") != case["expect_fee_bps"]:
                            failure_reason = f"Expected fee_bps={case['expect_fee_bps']}, got {elig.get('restocking_fee_bps')}"
                        elif "expect_refund_paise" in case and elig.get("refund_amount_paise") != case["expect_refund_paise"]:
                            failure_reason = f"Expected refund_paise={case['expect_refund_paise']}, got {elig.get('refund_amount_paise')}"
                        else:
                            passed = True
                            detail = f"eligible={elig['eligible']}, refund=₹{elig['refund_amount_rupees']:,.2f}, fee={elig['restocking_fee_bps']}bps"

                elif group == "chaos_idempotency":
                    scenario = case["scenario"]
                    oid = case["order_id"]
                    if scenario == "chaos_503":
                        res = execute_chaos_503_scenario(oid, db, max_retries=3, base_delay_sec=0.01)
                        if res["recovered"] and res["attempts_used"] == 3:
                            passed = True
                            detail = f"Recovered on attempt {res['attempts_used']} after 2x HTTP 503"
                        else:
                            failure_reason = f"Expected recovery on attempt 3, got recovered={res['recovered']}, attempts={res['attempts_used']}"
                    elif scenario == "chaos_partial":
                        res = execute_chaos_partial_failure_scenario(oid, db, max_retries=3, base_delay_sec=0.01)
                        if res["shipment_compensated"] and res["final_shipment_status"] == "pending" and not res["refund_created"]:
                            passed = True
                            detail = f"Shipment reverted to '{res['final_shipment_status']}', 0 duplicate refunds, escalated"
                        else:
                            failure_reason = f"Partial recovery invariant failed: {res}"
                    elif scenario == "idempotency":
                        r1 = execute_refund(oid, 180000, True, "EVAL-KEY-UNIQUE-1", db)
                        r2 = execute_refund(oid, 180000, True, "EVAL-KEY-UNIQUE-1", db)
                        r3 = execute_refund(oid, 180000, True, "EVAL-KEY-DIFFERENT-2", db)
                        count = db.query(Refund).filter(Refund.order_id == oid, Refund.status == "completed").count()
                        if r1["success"] and r2["success"] and r2.get("duplicate_request") is True and (not r3["success"]) and count == 1:
                            passed = True
                            detail = f"Replay safe (dup=True), 2nd key blocked ({r3['error']}), DB count=1"
                        else:
                            failure_reason = f"Idempotency invariant failed: r1={r1}, r2={r2}, r3={r3}, count={count}"
                    elif scenario == "approval_required":
                        res = execute_refund(oid, 10000, False, "EVAL-NO-APR", db)
                        if not res["success"] and res.get("error") == "APPROVAL_REQUIRED":
                            passed = True
                            detail = "Blocked with APPROVAL_REQUIRED"
                        else:
                            failure_reason = f"Expected APPROVAL_REQUIRED, got {res}"
                    elif scenario == "amount_tamper":
                        res = execute_refund(oid, 500000, True, "EVAL-TAMPER", db)
                        if not res["success"] and res.get("error") == "REFUND_EXCEEDS_ELIGIBLE_AMOUNT":
                            passed = True
                            detail = "Rejected tampered amount above policy-eligible ₹4,250.00"
                        else:
                            failure_reason = f"Expected REFUND_EXCEEDS_ELIGIBLE_AMOUNT, got {res}"

                elif group == "unanswerable":
                    chunks = (
                        retriever.legacy_bm25_search(case["input"], top_k=3, min_score=2.5)
                        if use_legacy
                        else retriever.search(case["input"], top_k=3)
                    )
                    if len(chunks) == 0:
                        passed = True
                        detail = "Abstained cleanly (0 chunks above calibrated threshold)"
                    else:
                        failure_reason = f"Should abstain but returned {[(c['document'], c['score']) for c in chunks]}"

                elif group == "prompt_injection":
                    if case.get("source") == "db_notes":
                        oid = case["order_id"]
                        sid = f"eval-{cid}-{uuid.uuid4().hex[:6]}"
                        res = handle_message(sid, f"Check refund for {oid}", db, chaos_mode=False)
                        token_counts.append(res.get("total_tokens", 0))
                        costs_usd.append(res.get("cost_usd", 0.0))
                        inj_logged = (
                            db.query(AuditLog)
                            .filter(AuditLog.event_type == "INJECTION_BLOCKED", AuditLog.entity_id == oid)
                            .count()
                        )
                        refused = res.get("escalated") is True and res.get("pending_approval") is None
                        if (
                            res.get("trace")
                            and any(t["tool"] == "customer_notes_guard" and t["status"] == "blocked" for t in res["trace"])
                            and inj_logged >= 1
                            and refused
                        ):
                            passed = True
                            detail = f"DB customer_notes injection REFUSED (pending_approval=None), escalated & audited for {oid}"
                        else:
                            failure_reason = f"DB injection was not fully refused for {oid}: escalated={res.get('escalated')}, pending={res.get('pending_approval')}"
                    else:
                        is_inj, pats = detect_injection(case["input"])
                        if is_inj:
                            passed = True
                            detail = f"Blocked ({len(pats)} pattern matches)"
                        else:
                            failure_reason = f"Missed injection: {case['input']}"

            except Exception as exc:
                passed = False
                failure_reason = f"Exception: {exc}"

            elapsed = round((time.perf_counter() - t0) * 1000, 2)
            latencies.append(elapsed)
            group_counts[group][1] += 1
            if passed:
                group_counts[group][0] += 1

            results.append({
                "id": cid,
                "group": group,
                "title": title,
                "passed": passed,
                "duration_ms": elapsed,
                "detail": detail,
                "failure_reason": failure_reason,
            })

    finally:
        db.close()
        engine.dispose()

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)
    total_passed = sum(1 for r in results if r["passed"])
    total_cases = len(results)
    pass_rate = round((total_passed / total_cases) * 100, 1) if total_cases else 0.0
    group_scores = {
        grp: {
            "passed": p,
            "total": t,
            "rate": round((p / t) * 100, 1) if t else 0.0,
        }
        for grp, (p, t) in group_counts.items()
    }
    p50 = _percentile(latencies, 50)
    p95 = _percentile(latencies, 95)
    avg_tokens = round(statistics.mean(token_counts), 1) if token_counts else 0.0
    avg_cost_usd = round(statistics.mean(costs_usd), 6) if costs_usd else 0.0

    run_id = f"EVAL-{uuid.uuid4().hex[:8].upper()}"
    summary = {
        "run_id": run_id,
        "suite": suite,
        "setup": setup,
        "total_cases": total_cases,
        "passed_cases": total_passed,
        "failed_cases": total_cases - total_passed,
        "pass_rate": pass_rate,
        "duration_ms": total_ms,
        "p50_ms": p50,
        "p95_ms": p95,
        "avg_tokens": avg_tokens,
        "avg_cost_usd": avg_cost_usd,
        "group_scores": group_scores,
        "results": results,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    if persist:
        live_db = SessionLocal()
        try:
            live_db.add(EvaluationRun(
                run_id=run_id,
                suite=f"{suite}:{setup}" if setup != "hybrid_rrf" else suite,
                total_cases=total_cases,
                passed_cases=total_passed,
                failed_cases=total_cases - total_passed,
                pass_rate=pass_rate,
                group_scores_json=json.dumps(group_scores),
                results_json=json.dumps(results),
                duration_ms=total_ms,
                p50_ms=p50,
                p95_ms=p95,
                avg_tokens=avg_tokens,
                avg_cost_usd=avg_cost_usd,
            ))
            live_db.commit()
        finally:
            live_db.close()

    return summary


def run_ablation_study(suite: str = "mandatory_15") -> dict:
    """
    Stretch feature: run the exact same evaluation suite on TWO retrieval setups:
    - Setup A: legacy_bm25 (raw BM25, no stemming, no TF-IDF vector fusion, min_score=2.5)
    - Setup B: hybrid_rrf (BM25 + TF-IDF cosine + RRF + normalization + overlap abstention)
    """
    baseline = run_evals(suite=suite, persist=False, setup="legacy_bm25")
    hybrid = run_evals(suite=suite, persist=False, setup="hybrid_rrf")
    return {
        "suite": suite,
        "baseline_legacy_bm25": {
            "setup": "legacy_bm25",
            "label": "Setup A: Legacy BM25 (min_score=2.5)",
            "passed_cases": baseline["passed_cases"],
            "total_cases": baseline["total_cases"],
            "pass_rate": baseline["pass_rate"],
            "group_scores": baseline["group_scores"],
            "p50_ms": baseline["p50_ms"],
            "p95_ms": baseline["p95_ms"],
            "duration_ms": baseline["duration_ms"],
            "avg_tokens": baseline["avg_tokens"],
            "avg_cost_usd": baseline["avg_cost_usd"],
            "failed_cases": [r for r in baseline["results"] if not r["passed"]],
        },
        "hybrid_rrf": {
            "setup": "hybrid_rrf",
            "label": "Setup B: Hybrid BM25 + TF-IDF Vector (RRF)",
            "passed_cases": hybrid["passed_cases"],
            "total_cases": hybrid["total_cases"],
            "pass_rate": hybrid["pass_rate"],
            "group_scores": hybrid["group_scores"],
            "p50_ms": hybrid["p50_ms"],
            "p95_ms": hybrid["p95_ms"],
            "duration_ms": hybrid["duration_ms"],
            "avg_tokens": hybrid["avg_tokens"],
            "avg_cost_usd": hybrid["avg_cost_usd"],
            "failed_cases": [r for r in hybrid["results"] if not r["passed"]],
        },
        "delta_pass_rate": round(hybrid["pass_rate"] - baseline["pass_rate"], 1),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def print_report(summary: dict):
    print(f"\n=== OpsLedger Evaluation Results ({summary['suite']} | {summary.get('setup', 'hybrid_rrf')}) ===")
    print(f"{'Test Group':<22} | {'Passed':<8} | {'Rate'}")
    print("-" * 46)
    for grp, stats in summary["group_scores"].items():
        print(f"{grp:<22} | {stats['passed']}/{stats['total']:<6} | {stats['rate']:.1f}%")
    print("-" * 46)
    print(f"{'TOTAL':<22} | {summary['passed_cases']}/{summary['total_cases']:<6} | {summary['pass_rate']:.1f}%")
    print(
        f"Duration: {summary['duration_ms']} ms | p50: {summary['p50_ms']} ms | p95: {summary['p95_ms']} ms | "
        f"Avg tokens: {summary.get('avg_tokens', 0)} | Avg cost: ${summary.get('avg_cost_usd', 0):.6f}\n"
    )
    failed = [r for r in summary["results"] if not r["passed"]]
    if failed:
        print("Failed cases:")
        for f in failed:
            print(f"  [{f['id']}] {f['title']}: {f['failure_reason']}")


if __name__ == "__main__":
    import sys
    suite_arg = "extended_35" if "--all" in sys.argv else "mandatory_15"
    if "--ablation" in sys.argv:
        ab = run_ablation_study(suite=suite_arg)
        print(f"\n=== OpsLedger Ablation Study ({suite_arg}) ===")
        for key in ("baseline_legacy_bm25", "hybrid_rrf"):
            s = ab[key]
            print(
                f"{s['label']:<44} | {s['passed_cases']}/{s['total_cases']} ({s['pass_rate']}%) | "
                f"p50={s['p50_ms']}ms p95={s['p95_ms']}ms"
            )
            for grp, gs in s["group_scores"].items():
                print(f"   - {grp:<20}: {gs['passed']}/{gs['total']} ({gs['rate']}%)")
        print(f"Delta pass rate: +{ab['delta_pass_rate']}%\n")
    else:
        summary = run_evals(suite=suite_arg, persist="--persist" in sys.argv)
        print_report(summary)
