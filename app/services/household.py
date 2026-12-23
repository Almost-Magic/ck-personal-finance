"""Household modules: budget, goals, investments, CGT, super, tax, insurance, net worth, reports."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

from app.clock import sydney_stamp, sydney_today
from typing import Any

from app.config import DATA_DIR
from app.services.calculators import DISCLAIMER, income_tax, stamp_duty_amount
from app.services.insights import detect_recurring, fees_and_duplicates, forecast, merchants, refunds, safe_to_spend
from app.services.statement_import import list_transactions

STORE = DATA_DIR / "personal-finance.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS budget_lines(
  id INTEGER PRIMARY KEY,
  category TEXT NOT NULL UNIQUE,
  monthly_amount REAL NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS investment_lots(
  id INTEGER PRIMARY KEY,
  asset_name TEXT NOT NULL,
  asset_class TEXT NOT NULL,
  acquired_on TEXT NOT NULL,
  quantity REAL NOT NULL,
  cost_base REAL NOT NULL,
  current_price REAL NOT NULL DEFAULT 0,
  franking_percent REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cgt_disposals(
  id INTEGER PRIMARY KEY,
  asset_name TEXT NOT NULL,
  disposed_on TEXT NOT NULL,
  quantity REAL NOT NULL,
  proceeds REAL NOT NULL,
  method TEXT NOT NULL,
  result_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS capital_losses(
  id INTEGER PRIMARY KEY,
  tax_year TEXT NOT NULL,
  amount REAL NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS super_funds(
  id INTEGER PRIMARY KEY,
  fund_name TEXT NOT NULL,
  member_number TEXT NOT NULL DEFAULT '',
  balance REAL NOT NULL DEFAULT 0,
  investment_option TEXT NOT NULL DEFAULT '',
  fee_percent REAL NOT NULL DEFAULT 0,
  employer_rate REAL NOT NULL DEFAULT 12,
  insurance_note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hecs_state(
  id INTEGER PRIMARY KEY CHECK (id = 1),
  balance REAL NOT NULL DEFAULT 0,
  income REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS insurance_policies(
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,
  provider TEXT NOT NULL,
  policy_number TEXT NOT NULL DEFAULT '',
  renewal_date TEXT NOT NULL,
  annual_premium REAL NOT NULL DEFAULT 0,
  coverage_amount REAL NOT NULL DEFAULT 0,
  excess REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS net_worth_snapshots(
  id INTEGER PRIMARY KEY,
  taken_on TEXT NOT NULL,
  assets REAL NOT NULL,
  liabilities REAL NOT NULL,
  net_worth REAL NOT NULL,
  detail_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS money_memory(
  id INTEGER PRIMARY KEY,
  note TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS money_rules(
  id INTEGER PRIMARY KEY,
  pattern TEXT NOT NULL,
  category TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_later(
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'parked',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS receipt_links(
  id INTEGER PRIMARY KEY,
  upload_id INTEGER,
  transaction_id INTEGER,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sinking_funds(
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  annual_amount REAL NOT NULL,
  saved_amount REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
"""

TAX_DISCLAIMER = "This is an estimate only, not tax advice. Your actual tax position depends on factors not captured here. Always confirm with a registered tax agent before lodging your return."
INVEST_DISCLAIMER = "Portfolio values and return calculations are for personal record-keeping only. Not financial advice. Past performance does not indicate future returns. Consult a licensed financial advisor for investment decisions."
CGT_DISCLAIMER = "CGT calculations are estimates based on the information you have entered. The ATO's rules are complex and individual circumstances vary. Confirm your CGT position with your accountant before lodging."
SUPER_DISCLAIMER = "Superannuation projections are estimates only. Actual outcomes depend on investment returns, fees, and contributions which may vary. This is not financial advice."


def _now() -> str:
    return sydney_stamp()


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(STORE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_household() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = _conn()
    try:
        with conn:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO hecs_state(id, balance, income) VALUES (1, 0, 0)")
    finally:
        conn.close()


def _rows(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    init_household()
    conn = _conn()
    try:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def _transactions() -> list[dict[str, Any]]:
    try:
        payload = list_transactions(None, 500)
        return payload.get("transactions") or payload.get("rows") or []
    except Exception:
        conn = _conn()
        try:
            rows = conn.execute(
                "SELECT id, tx_date AS date, description, amount, category FROM personal_transactions ORDER BY tx_date"
            ).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []
        finally:
            conn.close()


def spending_by_category(month: str | None = None) -> dict[str, float]:
    totals: dict[str, float] = {}
    for row in _transactions():
        day = str(row.get("tx_date") or row.get("date") or "")
        if month and not day.startswith(month):
            continue
        amount = float(row.get("amount") or 0)
        if amount >= 0:
            continue
        cat = str(row.get("category") or "Uncategorised")
        totals[cat] = round(totals.get(cat, 0.0) + abs(amount), 2)
    return totals


def suggest_budget() -> dict[str, Any]:
    totals = spending_by_category()
    months = {str(r.get("tx_date") or r.get("date") or "")[:7] for r in _transactions() if (r.get("tx_date") or r.get("date"))}
    n = max(1, len([m for m in months if m]))
    suggested = {cat: round(amount / n, 2) for cat, amount in totals.items()}
    return {"suggested": suggested, "months_used": n, "note": "Suggested from imported history. You can edit any line."}


def set_budget_line(category: str, monthly_amount: float) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO budget_lines(category, monthly_amount, created_at) VALUES (?, ?, ?) "
                "ON CONFLICT(category) DO UPDATE SET monthly_amount=excluded.monthly_amount",
                (category.strip(), float(monthly_amount), _now()),
            )
    finally:
        conn.close()
    return budget_vs_actual()


def budget_vs_actual(month: str | None = None) -> dict[str, Any]:
    month = month or sydney_today().strftime("%Y-%m")
    actual = spending_by_category(month)
    lines = _rows("SELECT category, monthly_amount FROM budget_lines ORDER BY category")
    today = sydney_today()
    days_in_month = (date(today.year + (today.month == 12), 1 if today.month == 12 else today.month + 1, 1) - timedelta(days=1)).day
    day = today.day if today.strftime("%Y-%m") == month else days_in_month
    remaining_days = max(0, days_in_month - day)
    rows = []
    for line in lines:
        cat = line["category"]
        budget = float(line["monthly_amount"])
        spent = float(actual.get(cat, 0.0))
        pace = (spent / max(1, day)) * days_in_month
        variance = round(spent - budget, 2)
        rows.append({
            "category": cat,
            "budget": budget,
            "actual": spent,
            "variance": variance,
            "variance_percent": round((variance / budget) * 100, 1) if budget else None,
            "forecast_month_end": round(pace, 2),
            "forecast_note": (
                f"At this rate {cat} finishes the month around ${pace:.2f}."
                if spent else f"No {cat} spending recorded yet this month."
            ),
            "progress": f"You're {min(100, round((spent / budget) * 100) if budget else 0)}% of the way through this category budget.",
        })
    unbudgeted = [
        {"category": cat, "actual": amount, "budget": 0, "variance": amount}
        for cat, amount in actual.items() if cat not in {r["category"] for r in rows}
    ]
    return {
        "month": month,
        "days_remaining": remaining_days,
        "rows": rows,
        "unbudgeted": unbudgeted,
        "empty": not lines and not actual,
        "honesty": (
            "Import a statement and set a budget to see variance."
            if not actual and not lines and not _transactions()
            else (
                "Imported rows exist, but none fall in this Sydney month yet. Variance will appear when this month has spending."
                if not actual
                else "Variance uses imported spending for this month."
            )
        ),
    }


def goals_progress() -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        goals = [dict(r) for r in conn.execute("SELECT * FROM savings_goals WHERE COALESCE(demo_hidden,0)=0 ORDER BY id").fetchall()]
    except Exception:
        goals = []
    finally:
        conn.close()
    today = sydney_today()
    out = []
    for goal in goals:
        target = float(goal.get("target_amount") or 0)
        saved = float(goal.get("saved_amount") or 0)
        percent = round((saved / target) * 100, 1) if target else 0
        target_date = goal.get("target_date")
        back_on_track = None
        status = "on track"
        if target_date:
            try:
                due = date.fromisoformat(str(target_date)[:10])
                months_left = max(1, (due.year - today.year) * 12 + due.month - today.month)
                needed = max(0.0, target - saved)
                monthly_needed = needed / months_left
                # crude current pace: saved / months since created, fallback 0
                back_on_track = {
                    "monthly_needed": round(monthly_needed, 2),
                    "daily_needed": round(monthly_needed / 30, 2),
                    "wording": (
                        f"You're {percent}% of the way to {goal.get('name')}. "
                        f"To reach the target by {due.strftime('%d/%m/%Y')}, set aside about ${monthly_needed:.2f} a month."
                    ),
                }
                if saved < target and due < today:
                    status = "behind"
                elif percent >= 100:
                    status = "ahead"
            except ValueError:
                pass
        out.append({
            **goal,
            "progress_percent": percent,
            "progress_wording": f"You're {percent}% of the way to {goal.get('name')}.",
            "status": status,
            "back_on_track": back_on_track,
        })
    return {"goals": out, "empty": not out, "honesty": "Add a goal to see progress and the back-on-track number." if not out else "Progress uses the amounts stored for each goal."}


def add_goal(name: str, target_amount: float, saved_amount: float = 0, target_date: str | None = None) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        profile = conn.execute("SELECT id FROM personal_profiles ORDER BY id LIMIT 1").fetchone()
        profile_id = int(profile["id"]) if profile else 1
        with conn:
            conn.execute(
                "INSERT INTO savings_goals(profile_id, name, target_amount, saved_amount, target_date, status) VALUES (?, ?, ?, ?, ?, 'tracking')",
                (profile_id, name, target_amount, saved_amount, target_date),
            )
    finally:
        conn.close()
    return goals_progress()


def add_lot(payload: dict[str, Any]) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                """INSERT INTO investment_lots(asset_name, asset_class, acquired_on, quantity, cost_base, current_price, franking_percent, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    payload.get("asset_name"),
                    payload.get("asset_class") or "ASX shares",
                    payload.get("acquired_on"),
                    float(payload.get("quantity") or 0),
                    float(payload.get("cost_base") or 0),
                    float(payload.get("current_price") or 0),
                    float(payload.get("franking_percent") or 0),
                    _now(),
                ),
            )
    finally:
        conn.close()
    return portfolio()


def portfolio() -> dict[str, Any]:
    lots = _rows("SELECT * FROM investment_lots ORDER BY asset_name, acquired_on, id")
    holdings: dict[str, dict[str, Any]] = {}
    total_cost = 0.0
    total_value = 0.0
    for lot in lots:
        qty = float(lot["quantity"])
        cost = float(lot["cost_base"])
        price = float(lot["current_price"] or 0)
        value = qty * price
        total_cost += cost
        total_value += value
        item = holdings.setdefault(lot["asset_name"], {
            "asset_name": lot["asset_name"],
            "asset_class": lot["asset_class"],
            "quantity": 0.0,
            "cost_base": 0.0,
            "market_value": 0.0,
            "lots": [],
        })
        item["quantity"] += qty
        item["cost_base"] += cost
        item["market_value"] += value
        item["lots"].append(lot)
    allocation: dict[str, float] = {}
    for item in holdings.values():
        item["unrealised"] = round(item["market_value"] - item["cost_base"], 2)
        allocation[item["asset_class"]] = round(allocation.get(item["asset_class"], 0) + item["market_value"], 2)
    return {
        "lots": lots,
        "holdings": list(holdings.values()),
        "total_cost": round(total_cost, 2),
        "total_value": round(total_value, 2),
        "unrealised": round(total_value - total_cost, 2),
        "allocation": allocation,
        "disclaimer": INVEST_DISCLAIMER,
        "price_note": "Prices are the figures you enter. No live price feed is used.",
    }


def _held_days(acquired: str, disposed: str) -> int:
    return (date.fromisoformat(disposed) - date.fromisoformat(acquired)).days


def _apply_method(lots: list[dict[str, Any]], quantity: float, proceeds: float, disposed_on: str, method: str, specific_ids: list[int] | None = None) -> dict[str, Any]:
    remaining = quantity
    proceeds_left = proceeds
    used = []
    ordered = list(lots)
    if method == "LIFO":
        ordered = list(reversed(lots))
    elif method == "SPECIFIC" and specific_ids:
        ordered = [lot for lot in lots if int(lot["id"]) in specific_ids]
    gain = 0.0
    taxable = 0.0
    for lot in ordered:
        if remaining <= 0:
            break
        available = float(lot["quantity"])
        take = min(available, remaining)
        if take <= 0:
            continue
        cost_portion = float(lot["cost_base"]) * (take / available)
        proceeds_portion = proceeds * (take / quantity)
        lot_gain = proceeds_portion - cost_portion
        days = _held_days(lot["acquired_on"], disposed_on)
        discount = lot_gain > 0 and days > 365
        lot_taxable = lot_gain * 0.5 if discount else lot_gain
        gain += lot_gain
        taxable += lot_taxable
        used.append({
            "lot_id": lot["id"],
            "quantity": take,
            "cost_base": round(cost_portion, 2),
            "proceeds": round(proceeds_portion, 2),
            "gain": round(lot_gain, 2),
            "held_days": days,
            "discount_applies": discount,
            "taxable": round(lot_taxable, 2),
            "timing": None if discount or lot_gain <= 0 else f"Wait {max(0, 366 - days)} more days and this lot may qualify for the 50% discount.",
        })
        remaining -= take
        proceeds_left -= proceeds_portion
    return {
        "method": method,
        "lots_used": used,
        "capital_gain": round(gain, 2),
        "net_taxable_gain": round(taxable, 2),
        "quantity_unfilled": round(remaining, 6),
    }


def cgt_wizard(asset_name: str, quantity: float, proceeds: float, disposed_on: str, specific_ids: list[int] | None = None) -> dict[str, Any]:
    lots = [lot for lot in _rows("SELECT * FROM investment_lots WHERE asset_name = ? ORDER BY acquired_on, id", (asset_name,))]
    if not lots:
        raise ValueError("Add purchase lots for that asset first.")
    fifo = _apply_method(lots, quantity, proceeds, disposed_on, "FIFO")
    lifo = _apply_method(lots, quantity, proceeds, disposed_on, "LIFO")
    specific = _apply_method(lots, quantity, proceeds, disposed_on, "SPECIFIC", specific_ids or [lots[0]["id"]])
    methods = [fifo, lifo, specific]
    best = min(methods, key=lambda m: m["net_taxable_gain"] if m["capital_gain"] > 0 else m["capital_gain"])
    losses = _rows("SELECT * FROM capital_losses ORDER BY id")
    carried = sum(float(r["amount"]) for r in losses)
    after_losses = max(0.0, float(best["net_taxable_gain"]) - carried) if best["capital_gain"] > 0 else best["net_taxable_gain"]
    return {
        "asset_name": asset_name,
        "quantity": quantity,
        "proceeds": proceeds,
        "disposed_on": disposed_on,
        "methods": methods,
        "optimiser": {"lowest_taxable_method": best["method"], "net_taxable_gain": best["net_taxable_gain"]},
        "carried_forward_losses": carried,
        "net_taxable_gain_after_losses": round(after_losses, 2),
        "loss_note": (
            f"You have ${carried:,.2f} in carried-forward capital losses. After applying these, the net taxable capital gain is ${after_losses:,.2f}."
            if carried
            else "No carried-forward capital losses are recorded."
        ),
        "disclaimer": CGT_DISCLAIMER,
    }


def record_disposal(asset_name: str, quantity: float, proceeds: float, disposed_on: str, method: str) -> dict[str, Any]:
    result = cgt_wizard(asset_name, quantity, proceeds, disposed_on)
    chosen = next(m for m in result["methods"] if m["method"] == method)
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO cgt_disposals(asset_name, disposed_on, quantity, proceeds, method, result_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (asset_name, disposed_on, quantity, proceeds, method, json.dumps(chosen), _now()),
            )
            remaining = quantity
            lots = [dict(r) for r in conn.execute("SELECT * FROM investment_lots WHERE asset_name = ? ORDER BY acquired_on, id", (asset_name,)).fetchall()]
            if method == "LIFO":
                lots = list(reversed(lots))
            for lot in lots:
                if remaining <= 0:
                    break
                take = min(float(lot["quantity"]), remaining)
                new_qty = float(lot["quantity"]) - take
                new_cost = float(lot["cost_base"]) * (new_qty / float(lot["quantity"])) if lot["quantity"] else 0
                if new_qty <= 1e-9:
                    conn.execute("DELETE FROM investment_lots WHERE id = ?", (lot["id"],))
                else:
                    conn.execute("UPDATE investment_lots SET quantity = ?, cost_base = ? WHERE id = ?", (new_qty, new_cost, lot["id"]))
                remaining -= take
    finally:
        conn.close()
    return {"recorded": True, "result": chosen, "disclaimer": CGT_DISCLAIMER}


def add_capital_loss(tax_year: str, amount: float, note: str = "") -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO capital_losses(tax_year, amount, note, created_at) VALUES (?, ?, ?, ?)",
                (tax_year, amount, note, _now()),
            )
    finally:
        conn.close()
    return {"losses": _rows("SELECT * FROM capital_losses ORDER BY id")}


def add_super_fund(payload: dict[str, Any]) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                """INSERT INTO super_funds(fund_name, member_number, balance, investment_option, fee_percent, employer_rate, insurance_note, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    payload.get("fund_name"),
                    payload.get("member_number") or "",
                    float(payload.get("balance") or 0),
                    payload.get("investment_option") or "",
                    float(payload.get("fee_percent") or 0),
                    float(payload.get("employer_rate") or 12),
                    payload.get("insurance_note") or "",
                    _now(),
                ),
            )
    finally:
        conn.close()
    return super_intelligence()


def set_hecs(balance: float, income: float) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute("UPDATE hecs_state SET balance = ?, income = ? WHERE id = 1", (balance, income))
    finally:
        conn.close()
    return super_intelligence()


def super_intelligence() -> dict[str, Any]:
    funds = _rows("SELECT * FROM super_funds ORDER BY id")
    hecs = _rows("SELECT * FROM hecs_state WHERE id = 1")
    total = sum(float(f["balance"]) for f in funds)
    fees = sum(float(f["balance"]) * float(f["fee_percent"]) / 100.0 for f in funds)
    projection = total
    annual_contrib = 0.0
    for fund in funds:
        annual_contrib += float(fund["balance"]) * float(fund["employer_rate"]) / 100.0
    for _ in range(20):
        projection = projection * 1.07 + annual_contrib
    consolidation = None
    if len(funds) > 1:
        cheapest = min(funds, key=lambda f: float(f["fee_percent"]))
        consolidation = {
            "suggested_fund": cheapest["fund_name"],
            "estimated_annual_fee_now": round(fees, 2),
            "note": "Fee comparison uses the percentages you entered. This is not a recommendation to switch.",
        }
    from app.services.calculators import hecs as hecs_calc
    hecs_row = hecs[0] if hecs else {"balance": 0, "income": 0}
    return {
        "funds": funds,
        "total_balance": round(total, 2),
        "estimated_annual_fees": round(fees, 2),
        "projection_20_years": round(projection, 2),
        "consolidation": consolidation,
        "hecs": hecs_calc({"income": hecs_row["income"], "hecs_balance": hecs_row["balance"]})["result"] | {"balance": hecs_row["balance"], "income": hecs_row["income"]},
        "disclaimer": SUPER_DISCLAIMER,
    }


def tax_estimate(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    salary = float(payload.get("salary") or 0)
    dividends = float(payload.get("dividends") or 0)
    franking = float(payload.get("franking_credits") or 0)
    rental = float(payload.get("rental_income") or 0)
    capital_gains = float(payload.get("capital_gains") or 0)
    other = float(payload.get("other_income") or 0)
    deductions = float(payload.get("deductions") or 0)
    withheld = float(payload.get("payg_withheld") or 0)
    private_health = bool(payload.get("private_health"))
    gross = salary + dividends + franking + rental + capital_gains + other
    taxable = max(0.0, gross - deductions)
    tax = income_tax(taxable)
    mls = 0.0 if private_health or taxable < 97000 else taxable * 0.01
    payable = tax["total"] + mls - franking
    return {
        "gross_income": round(gross, 2),
        "taxable_income": round(taxable, 2),
        "tax": tax,
        "franking_credits": round(franking, 2),
        "medicare_levy_surcharge": round(mls, 2),
        "payg_withheld": round(withheld, 2),
        "estimated_payable_or_refund": round(payable - withheld, 2),
        "disclaimer": TAX_DISCLAIMER,
    }


def add_policy(payload: dict[str, Any]) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                """INSERT INTO insurance_policies(kind, provider, policy_number, renewal_date, annual_premium, coverage_amount, excess, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    payload.get("kind"),
                    payload.get("provider"),
                    payload.get("policy_number") or "",
                    payload.get("renewal_date"),
                    float(payload.get("annual_premium") or 0),
                    float(payload.get("coverage_amount") or 0),
                    float(payload.get("excess") or 0),
                    _now(),
                ),
            )
    finally:
        conn.close()
    return insurance_tracker()


def insurance_tracker() -> dict[str, Any]:
    policies = _rows("SELECT * FROM insurance_policies ORDER BY renewal_date, id")
    today = sydney_today()
    alerts = []
    kinds = {p["kind"] for p in policies}
    for policy in policies:
        try:
            renewal = date.fromisoformat(policy["renewal_date"])
        except ValueError:
            continue
        days = (renewal - today).days
        if days <= 30:
            alerts.append({
                "policy": policy["provider"],
                "kind": policy["kind"],
                "days": days,
                "wording": f"Your {policy['kind']} policy renews in {days} days (${float(policy['annual_premium']):.2f} due)." if days >= 0 else f"Your {policy['kind']} renewal date has passed.",
            })
    gaps = []
    for needed in ("Home and contents", "Car", "Life", "Income protection", "Health"):
        if needed not in kinds:
            gaps.append(f"No {needed.lower()} policy is recorded yet.")
    total = sum(float(p["annual_premium"]) for p in policies)
    return {
        "policies": policies,
        "annual_premiums": round(total, 2),
        "alerts": alerts,
        "gaps": gaps,
        "summary": f"You're recording ${total:.2f} a year across {len(policies)} policies." if policies else "Add a policy to see renewals and cover.",
    }


def _account_groups() -> list[dict[str, Any]]:
    conn = _conn()
    try:
        return [dict(r) for r in conn.execute("SELECT name, group_type, current_balance FROM personal_account_groups WHERE COALESCE(demo_hidden,0)=0").fetchall()]
    except Exception:
        return []
    finally:
        conn.close()


def net_worth() -> dict[str, Any]:
    accounts = _account_groups()
    assets = 0.0
    liabilities = 0.0
    asset_rows = []
    liability_rows = []
    liability_types = {"liability", "credit", "loan", "mortgage", "hecs", "debt"}
    for acc in accounts:
        bal = float(acc["current_balance"] or 0)
        kind = str(acc["group_type"] or "").lower()
        if kind in liability_types or bal < 0:
            liabilities += abs(bal)
            liability_rows.append(acc)
        else:
            assets += bal
            asset_rows.append(acc)
    port = portfolio()
    assets += float(port["total_value"])
    super_total = float(super_intelligence()["total_balance"])
    assets += super_total
    debts = []
    conn = _conn()
    try:
        debts = [dict(r) for r in conn.execute("SELECT name, current_balance FROM debt_plans WHERE COALESCE(demo_hidden,0)=0").fetchall()]
    except Exception:
        debts = []
    finally:
        conn.close()
    for debt in debts:
        liabilities += float(debt["current_balance"] or 0)
    hecs_bal = float((_rows("SELECT balance FROM hecs_state WHERE id = 1") or [{"balance": 0}])[0]["balance"])
    liabilities += hecs_bal
    snapshots = _rows("SELECT * FROM net_worth_snapshots ORDER BY taken_on, id")
    net = assets - liabilities
    change = None
    if snapshots:
        prev = float(snapshots[-1]["net_worth"])
        change = round(net - prev, 2)
    return {
        "assets": round(assets, 2),
        "liabilities": round(liabilities, 2),
        "net_worth": round(net, 2),
        "asset_rows": asset_rows,
        "liability_rows": liability_rows,
        "portfolio_value": port["total_value"],
        "super_balance": super_total,
        "hecs_balance": hecs_bal,
        "snapshots": snapshots,
        "change_since_last_snapshot": change,
        "wording": f"Your net worth is ${net:,.2f}." + (f" That is ${change:,.2f} since the last snapshot." if change is not None else ""),
    }


def snapshot_net_worth() -> dict[str, Any]:
    current = net_worth()
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO net_worth_snapshots(taken_on, assets, liabilities, net_worth, detail_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (sydney_today().isoformat(), current["assets"], current["liabilities"], current["net_worth"], json.dumps(current, default=str), _now()),
            )
    finally:
        conn.close()
    return net_worth()


def debt_strategies() -> dict[str, Any]:
    conn = _conn()
    try:
        debts = [dict(r) for r in conn.execute("SELECT * FROM debt_plans WHERE COALESCE(demo_hidden,0)=0").fetchall()]
    except Exception:
        debts = []
    finally:
        conn.close()
    avalanche = sorted(debts, key=lambda d: float(d.get("interest_rate") or 0), reverse=True)
    snowball = sorted(debts, key=lambda d: float(d.get("current_balance") or 0))
    total = sum(float(d.get("current_balance") or 0) for d in debts)
    repay = sum(float(d.get("repayment_amount") or 0) for d in debts)
    return {
        "debts": debts,
        "total_debt": round(total, 2),
        "total_repayments": round(repay, 2),
        "avalanche": [{"name": d["name"], "interest_rate": d.get("interest_rate"), "balance": d.get("current_balance")} for d in avalanche],
        "snowball": [{"name": d["name"], "balance": d.get("current_balance")} for d in snowball],
        "note": "Avalanche pays the highest interest first. Snowball pays the smallest balance first. No payment is made by this app.",
    }


def add_memory(note: str) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute("INSERT INTO money_memory(note, created_at) VALUES (?, ?)", (note, _now()))
    finally:
        conn.close()
    return {"notes": _rows("SELECT * FROM money_memory ORDER BY id DESC")}


def add_rule(pattern: str, category: str) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute("INSERT INTO money_rules(pattern, category, created_at) VALUES (?, ?, ?)", (pattern, category, _now()))
    finally:
        conn.close()
    return {"rules": _rows("SELECT * FROM money_rules ORDER BY id")}


def park_review(title: str, detail: str = "") -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute("INSERT INTO review_later(title, detail, created_at) VALUES (?, ?, ?)", (title, detail, _now()))
    finally:
        conn.close()
    return {"items": _rows("SELECT * FROM review_later ORDER BY id DESC")}


def add_sinking_fund(name: str, annual_amount: float, saved_amount: float = 0) -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO sinking_funds(name, annual_amount, saved_amount, created_at) VALUES (?, ?, ?, ?)",
                (name, annual_amount, saved_amount, _now()),
            )
    finally:
        conn.close()
    return sinking_funds()


def sinking_funds() -> dict[str, Any]:
    funds = _rows("SELECT * FROM sinking_funds ORDER BY id")
    for fund in funds:
        monthly = float(fund["annual_amount"]) / 12.0
        fund["monthly_pace"] = round(monthly, 2)
        fund["progress_wording"] = f"You're {round((float(fund['saved_amount']) / float(fund['annual_amount'])) * 100, 1) if fund['annual_amount'] else 0}% of the way to {fund['name']}."
    return {"funds": funds}


def receipt_matcher() -> dict[str, Any]:
    uploads = []
    conn = _conn()
    try:
        uploads = [dict(r) for r in conn.execute("SELECT id, original_filename, created_at FROM user_upload_receipts ORDER BY id DESC").fetchall()]
    except Exception:
        uploads = []
    links = _rows("SELECT * FROM receipt_links ORDER BY id DESC")
    txs = _transactions()[:50]
    proposals = []
    for upload in uploads:
        name = str(upload["original_filename"]).lower()
        for tx in txs:
            desc = str(tx.get("description") or "").lower()
            token = name.split(".")[0]
            if token and token[:6] in desc:
                proposals.append({"upload_id": upload["id"], "transaction_id": tx.get("id"), "filename": upload["original_filename"], "transaction": tx})
    return {"uploads": uploads, "transactions": txs, "proposals": proposals, "links": links}


def confirm_receipt_link(upload_id: int, transaction_id: int, note: str = "") -> dict[str, Any]:
    init_household()
    conn = _conn()
    try:
        with conn:
            conn.execute(
                "INSERT INTO receipt_links(upload_id, transaction_id, note, created_at) VALUES (?, ?, ?, ?)",
                (upload_id, transaction_id, note, _now()),
            )
    finally:
        conn.close()
    return receipt_matcher()


def evidence_gaps() -> dict[str, Any]:
    txs = [t for t in _transactions() if float(t.get("amount") or 0) < 0]
    links = {int(r["transaction_id"]) for r in _rows("SELECT transaction_id FROM receipt_links") if r.get("transaction_id")}
    missing = [t for t in txs if int(t.get("id") or 0) not in links]
    return {
        "missing_count": len(missing),
        "missing": missing[:50],
        "wording": f"{len(missing)} spends have no linked receipt yet." if missing else "Every listed spend has a linked receipt, or there are no spends yet.",
    }


def monthly_run_rate() -> dict[str, Any]:
    month = sydney_today().strftime("%Y-%m")
    actual = spending_by_category(month)
    total = sum(actual.values())
    day = sydney_today().day
    pace = (total / max(1, day)) * 30
    return {
        "month": month,
        "spent_so_far": round(total, 2),
        "daily_pace": round(total / max(1, day), 2),
        "month_pace": round(pace, 2),
        "by_category": actual,
        "honesty": "Import a statement to see this month's spending pace." if not actual else "Pace uses imported spending so far this month.",
    }


def what_changed() -> dict[str, Any]:
    today = sydney_today()
    this_month = today.strftime("%Y-%m")
    prev = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    now = spending_by_category(this_month)
    before = spending_by_category(prev)
    cats = sorted(set(now) | set(before))
    rows = []
    for cat in cats:
        delta = round(now.get(cat, 0) - before.get(cat, 0), 2)
        rows.append({"category": cat, "this_month": now.get(cat, 0), "last_month": before.get(cat, 0), "change": delta})
    merchants_now = {str(t.get("description")) for t in _transactions() if str(t.get("tx_date") or t.get("date") or "").startswith(this_month)}
    merchants_prev = {str(t.get("description")) for t in _transactions() if str(t.get("tx_date") or t.get("date") or "").startswith(prev)}
    return {
        "rows": rows,
        "new_merchants": sorted(merchants_now - merchants_prev),
        "gone_merchants": sorted(merchants_prev - merchants_now),
        "honesty": "Import statements covering two months to see what changed." if not now and not before else "Change compares this month with last month.",
    }


def cancellation_finder() -> dict[str, Any]:
    items = [r for r in detect_recurring() if r.get("kind") == "subscription"]
    routes = []
    for item in items:
        merchant = item.get("merchant")
        routes.append({
            "merchant": merchant,
            "annual_cost": item.get("annual_cost"),
            "route": f"Open the {merchant} account page or the app store subscriptions list. This app does not cancel anything for you.",
        })
    return {"subscriptions": routes, "note": "Cancellation stays with you. Nothing is contacted."}


def renewal_centre() -> dict[str, Any]:
    bills = [r for r in detect_recurring() if r.get("kind") == "bill"]
    policies = insurance_tracker()["alerts"]
    return {"bills": bills, "insurance_alerts": policies}


def dispute_pack(transaction_id: int | None = None) -> dict[str, Any]:
    txs = _transactions()
    tx = next((t for t in txs if int(t.get("id") or 0) == int(transaction_id or 0)), txs[0] if txs else None)
    links = receipt_matcher()["links"]
    return {
        "charge": tx,
        "receipts": links,
        "timeline": [
            "Charge appears on the imported statement.",
            "Gather the receipt if you have one.",
            "Send the pack yourself. This app does not contact the bank or merchant.",
        ],
        "note": "Private evidence pack only.",
    }


def tax_evidence_pack() -> dict[str, Any]:
    income = sum(float(t.get("amount") or 0) for t in _transactions() if float(t.get("amount") or 0) > 0)
    gaps = evidence_gaps()
    return {
        "income_total": round(income, 2),
        "gaps": gaps,
        "disclaimer": TAX_DISCLAIMER,
        "note": "Evidence organisation only.",
    }


def named_reports() -> dict[str, Any]:
    return {
        "forecast": forecast(),
        "subscriptions": [r for r in detect_recurring() if r.get("kind") == "subscription"],
        "bills_and_renewals": renewal_centre(),
        "evidence": {"gaps": evidence_gaps(), "matches": receipt_matcher()},
        "refunds": refunds(),
        "spending_change": what_changed(),
        "data_quality": data_quality(),
        "monthly_story_ready": True,
    }


def data_quality() -> dict[str, Any]:
    txs = _transactions()
    missing_cat = [t for t in txs if str(t.get("category") or "") in {"", "Uncategorised"}]
    fees = fees_and_duplicates()
    return {
        "transaction_count": len(txs),
        "uncategorised": len(missing_cat),
        "duplicates": fees.get("duplicates") or fees.get("duplicate_groups") or [],
        "honesty": "Import a statement to check data quality." if not txs else "Quality checks run on imported rows only.",
    }


def local_ask(prompt: str) -> dict[str, Any]:
    text = (prompt or "").strip().lower()
    txs = _transactions()
    if not text:
        raise ValueError("Ask a question first.")
    if "changed" in text and "import" in text:
        from app.services.statement_import import last_import_change
        change = last_import_change()
        line_bits = []
        for row in change.get("lines") or []:
            line_bits.append(
                f"{row.get('kind')}: {row.get('date')} {row.get('description')} "
                f"statement {row.get('statement_amount')} / ledger {row.get('ledger_amount')} "
                f"({row.get('category_reason') or 'no category reason'})"
            )
        answer = change["answer"] + ((" Lines: " + "; ".join(line_bits)) if line_bits else "")
        return {
            "text": answer,
            "model": "local-records",
            "provider": "local-records",
            "provider_called": False,
            "external_calls": False,
            "rows_used": len(change.get("lines") or []),
            "lines": change.get("lines") or [],
        }
    elif "changed" in text:
        changed = what_changed()
        lines = [f"{row['category']}: {row['change']:+.2f}" for row in changed["rows"][:8]]
        answer = "What changed since last month, from imported rows: " + ("; ".join(lines) if lines else "not enough history yet.")
    elif "spend" in text or "spent" in text:
        month = sydney_today().strftime("%Y-%m")
        totals = spending_by_category(month)
        answer = "Spending this month from imported rows: " + (", ".join(f"{k} ${v:.2f}" for k, v in totals.items()) or "no imported spending yet.")
    elif "subscription" in text:
        subs = [r for r in detect_recurring() if r.get("kind") == "subscription"]
        answer = "Subscriptions found: " + (", ".join(f"{s['merchant']} ${s['amount']}" for s in subs) or "none detected yet.")
    elif "safe" in text:
        sts = safe_to_spend()
        answer = sts.get("honesty") if not sts.get("transactions_seen") else f"Safe-to-spend estimate is ${sts.get('safe_total')}."
    else:
        answer = (
            f"I can read {len(txs)} imported rows on this machine. "
            "Ask about spending, subscriptions, what changed, or safe-to-spend. "
            "A local model is optional; this answer used the local records only."
        )
    return {
        "text": answer,
        "model": "local-records",
        "provider": "local-records",
        "provider_called": False,
        "external_calls": False,
        "rows_used": min(len(txs), 12),
    }


def focus_prompt() -> dict[str, Any]:
    budget = budget_vs_actual()
    goals = goals_progress()
    txs = _transactions()
    if budget["rows"]:
        worst = max(budget["rows"], key=lambda r: r["variance"])
        text = worst["forecast_note"]
        next_action = "Open Budget vs actual."
    elif goals["goals"]:
        text = goals["goals"][0]["progress_wording"]
        next_action = "Open Goals."
    elif txs:
        text = f"{len(txs)} imported rows are on this computer. Set a budget line to see this month's variance."
        next_action = "Open Budget vs actual."
    else:
        text = "Import a statement to see the one thing worth doing next."
        next_action = "Open Import, then Budget vs actual."
    return {"prompt": text, "next_action": next_action}


def overview_today() -> dict[str, Any]:
    sts = safe_to_spend()
    empty = not sts.get("transactions_seen")
    return {
        "safe_to_spend": None if empty else sts,
        "safe_to_spend_empty": "Import a statement to see this." if empty else None,
        "focus": focus_prompt(),
        "budget": budget_vs_actual(),
        "goals": goals_progress(),
    }
