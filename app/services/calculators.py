"""Fifteen session-only calculators. Results are returned, never stored."""

from __future__ import annotations

import csv
import io
import math
from typing import Any

DISCLAIMER = (
    "These figures are estimates for personal planning only. They are not financial, tax or credit advice."
)

# Simplified transfer-duty bands used as estimates. Labelled as estimates on every result.
STAMP_DUTY = {
    "NSW": [(0, 17000, 0, 0.0125), (17000, 36000, 212, 0.015), (36000, 97000, 497, 0.0175),
            (97000, 364000, 1564, 0.035), (364000, 1212000, 10909, 0.045), (1212000, None, 49069, 0.055)],
    "VIC": [(0, 25000, 0, 0.014), (25000, 130000, 350, 0.024), (130000, 960000, 2870, 0.06),
            (960000, None, 52670, 0.055)],
    "QLD": [(0, 5000, 0, 0.0), (5000, 75000, 0, 0.015), (75000, 540000, 1050, 0.035),
            (540000, 1000000, 17325, 0.045), (1000000, None, 38025, 0.0575)],
    "WA": [(0, 120000, 0, 0.019), (120000, 150000, 2280, 0.0285), (150000, 360000, 3135, 0.038),
           (360000, 725000, 11115, 0.0475), (725000, None, 28453, 0.0515)],
    "SA": [(0, 12000, 0, 0.01), (12000, 30000, 120, 0.02), (30000, 50000, 480, 0.03),
           (50000, 100000, 1080, 0.035), (100000, 200000, 2830, 0.04), (200000, 250000, 6830, 0.0425),
           (250000, 300000, 8955, 0.0475), (300000, 500000, 11330, 0.05), (500000, None, 21330, 0.055)],
    "TAS": [(0, 3000, 50, 0), (3000, 25000, 50, 0.0175), (25000, 75000, 435, 0.0225),
            (75000, 200000, 1560, 0.035), (200000, 375000, 5935, 0.04), (375000, 725000, 12935, 0.0425),
            (725000, None, 27810, 0.045)],
    "ACT": [(0, 260000, 0, 0.0049), (260000, 300000, 1274, 0.022), (300000, 500000, 2154, 0.034),
            (500000, 750000, 8954, 0.0432), (750000, 1000000, 19754, 0.059), (1000000, 1455000, 34504, 0.064),
            (1455000, None, 0, 0.0454)],
    "NT": [(0, 525000, 0, 0.0)],  # formula handled separately
}

# 2025-26 resident rates used as labelled estimates.
TAX_BANDS = [
    (0, 18200, 0.0),
    (18200, 45000, 0.16),
    (45000, 135000, 0.30),
    (135000, 190000, 0.37),
    (190000, None, 0.45),
]
MEDICARE_LEVY = 0.02
HECS_THRESHOLD = 67000.0  # 2025-26 labelled estimate


def _num(payload: dict[str, Any], key: str, default: float = 0.0) -> float:
    try:
        return float(payload.get(key, default) or default)
    except (TypeError, ValueError):
        return default


def _pmt(principal: float, annual_rate: float, years: float, extra: float = 0.0) -> dict[str, Any]:
    n = max(1, int(round(years * 12)))
    r = annual_rate / 100.0 / 12.0
    if r == 0:
        monthly = principal / n
    else:
        monthly = principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)
    monthly_with_extra = monthly + extra
    balance = principal
    months = 0
    interest = 0.0
    while balance > 0.005 and months < n * 2:
        interest_part = balance * r
        principal_part = min(balance, monthly_with_extra - interest_part)
        if principal_part <= 0:
            break
        balance -= principal_part
        interest += interest_part
        months += 1
    return {
        "monthly_repayment": round(monthly, 2),
        "monthly_with_extra": round(monthly_with_extra, 2),
        "months": months,
        "total_interest": round(interest, 2),
        "total_paid": round(principal + interest, 2),
    }


def loan(payload: dict[str, Any]) -> dict[str, Any]:
    result = _pmt(_num(payload, "principal"), _num(payload, "annual_rate"), _num(payload, "years", 5))
    return {"calculator": "loan", "result": result, "disclaimer": DISCLAIMER, "stored": False}


def mortgage(payload: dict[str, Any]) -> dict[str, Any]:
    result = _pmt(
        _num(payload, "principal"),
        _num(payload, "annual_rate"),
        _num(payload, "years", 30),
        extra=_num(payload, "extra_monthly"),
    )
    base = _pmt(_num(payload, "principal"), _num(payload, "annual_rate"), _num(payload, "years", 30))
    result["interest_saved_with_extra"] = round(base["total_interest"] - result["total_interest"], 2)
    result["months_saved"] = base["months"] - result["months"]
    return {"calculator": "mortgage", "result": result, "disclaimer": DISCLAIMER, "stored": False}


def offset(payload: dict[str, Any]) -> dict[str, Any]:
    principal = _num(payload, "principal")
    offset_balance = min(principal, _num(payload, "offset_balance"))
    rate = _num(payload, "annual_rate")
    years = _num(payload, "years", 30)
    without = _pmt(principal, rate, years)
    with_offset = _pmt(max(0.0, principal - offset_balance), rate, years)
    monthly_saving = round((principal * rate / 100.0 / 12.0) - (max(0.0, principal - offset_balance) * rate / 100.0 / 12.0), 2)
    return {
        "calculator": "offset",
        "result": {
            "monthly_interest_saved": monthly_saving,
            "interest_without_offset": without["total_interest"],
            "interest_with_offset": with_offset["total_interest"],
            "interest_saved": round(without["total_interest"] - with_offset["total_interest"], 2),
        },
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def stamp_duty_amount(state: str, value: float) -> float:
    state = (state or "NSW").upper()
    if state == "NT":
        v = value / 1000.0
        if value <= 525000:
            duty = (0.06571441 * v * v) + 15 * v
        else:
            duty = value * 0.0495
        return round(duty, 2)
    bands = STAMP_DUTY.get(state) or STAMP_DUTY["NSW"]
    duty = 0.0
    for low, high, base, rate in bands:
        if value > low and (high is None or value <= high or high is None):
            if high is None or value <= high:
                duty = base + (value - low) * rate
                break
        if high is None:
            duty = base + (value - low) * rate
    return round(duty, 2)


def stamp_duty(payload: dict[str, Any]) -> dict[str, Any]:
    state = str(payload.get("state") or "NSW").upper()
    value = _num(payload, "property_value")
    duty = stamp_duty_amount(state, value)
    return {
        "calculator": "stamp_duty",
        "result": {"state": state, "property_value": value, "estimated_duty": duty, "note": "Estimate using simplified published bands; confirm with the state revenue office."},
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def rent_vs_buy(payload: dict[str, Any]) -> dict[str, Any]:
    price = _num(payload, "property_value")
    deposit = _num(payload, "deposit")
    rate = _num(payload, "annual_rate")
    years = _num(payload, "years", 5)
    rent = _num(payload, "weekly_rent")
    state = str(payload.get("state") or "NSW")
    duty = stamp_duty_amount(state, price)
    loan_amt = max(0.0, price - deposit)
    repay = _pmt(loan_amt, rate, 30)
    buy_cost = deposit + duty + repay["monthly_repayment"] * 12 * years
    rent_cost = rent * 52 * years
    return {
        "calculator": "rent_vs_buy",
        "result": {
            "stamp_duty": duty,
            "monthly_repayment": repay["monthly_repayment"],
            "buy_cash_outlay_over_years": round(buy_cost, 2),
            "rent_paid_over_years": round(rent_cost, 2),
            "years": years,
            "note": "Cash comparison only; capital growth and selling costs are not included.",
        },
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def super_projection(payload: dict[str, Any]) -> dict[str, Any]:
    balance = _num(payload, "balance")
    contrib = _num(payload, "annual_contribution")
    growth = _num(payload, "growth_rate", 7) / 100.0
    years = int(_num(payload, "years", 20))
    value = balance
    for _ in range(max(0, years)):
        value = value * (1 + growth) + contrib
    return {
        "calculator": "super_projection",
        "result": {"projected_balance": round(value, 2), "years": years, "growth_rate_percent": growth * 100},
        "disclaimer": "Superannuation projections are estimates only. Actual outcomes depend on investment returns, fees, and contributions which may vary. This is not financial advice.",
        "stored": False,
    }


def income_tax(taxable: float) -> dict[str, Any]:
    tax = 0.0
    remaining_note = []
    for low, high, rate in TAX_BANDS:
        if taxable <= low:
            break
        top = taxable if high is None else min(taxable, high)
        slice_amt = max(0.0, top - low)
        tax += slice_amt * rate
        remaining_note.append({"from": low, "to": high, "rate": rate, "tax": round(slice_amt * rate, 2)})
    medicare = taxable * MEDICARE_LEVY if taxable > 26000 else 0.0
    marginal = 0.0
    for low, high, rate in TAX_BANDS:
        if taxable > low and (high is None or taxable <= high):
            marginal = rate
    return {
        "tax": round(tax, 2),
        "medicare_levy": round(medicare, 2),
        "total": round(tax + medicare, 2),
        "marginal_rate": marginal,
        "bands": remaining_note,
    }


def tax_bracket(payload: dict[str, Any]) -> dict[str, Any]:
    taxable = _num(payload, "taxable_income")
    result = income_tax(taxable)
    return {
        "calculator": "tax_bracket",
        "result": result,
        "disclaimer": "This is an estimate only, not tax advice. Your actual tax position depends on factors not captured here. Always confirm with a registered tax agent before lodging your return.",
        "stored": False,
    }


def hecs(payload: dict[str, Any]) -> dict[str, Any]:
    income = _num(payload, "income")
    balance = _num(payload, "hecs_balance")
    if income <= HECS_THRESHOLD:
        repayment = 0.0
        rate = 0.0
    else:
        # Marginal 15c per dollar over the threshold, capped at 10% of income — labelled estimate.
        repayment = min(balance, (income - HECS_THRESHOLD) * 0.15, income * 0.10)
        rate = repayment / income if income else 0.0
    years = (balance / repayment) if repayment else None
    return {
        "calculator": "hecs",
        "result": {
            "threshold": HECS_THRESHOLD,
            "estimated_annual_repayment": round(repayment, 2),
            "repayment_rate": round(rate, 4),
            "years_to_clear": None if years is None else round(years, 1),
            "note": "Uses a labelled 2025-26 threshold estimate. Confirm current ATO rates.",
        },
        "disclaimer": "This is an estimate only, not tax advice. Always confirm with a registered tax agent before lodging your return.",
        "stored": False,
    }


def dividend_yield(payload: dict[str, Any]) -> dict[str, Any]:
    price = _num(payload, "share_price")
    dividend = _num(payload, "annual_dividend")
    franking = min(1.0, max(0.0, _num(payload, "franking_percent", 100) / 100.0))
    company_tax = 0.30
    cash_yield = (dividend / price) if price else 0.0
    franking_credit = dividend * franking * company_tax / (1 - company_tax) if franking else 0.0
    grossed = dividend + franking_credit
    gross_yield = (grossed / price) if price else 0.0
    return {
        "calculator": "dividend_yield",
        "result": {
            "cash_yield_percent": round(cash_yield * 100, 2),
            "franking_credit": round(franking_credit, 2),
            "grossed_up_dividend": round(grossed, 2),
            "grossed_up_yield_percent": round(gross_yield * 100, 2),
        },
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def cgt_quick(payload: dict[str, Any]) -> dict[str, Any]:
    cost = _num(payload, "cost_base")
    proceeds = _num(payload, "proceeds")
    held_days = int(_num(payload, "held_days"))
    gain = proceeds - cost
    discount = 0.5 if held_days > 365 and gain > 0 else 0.0
    taxable = gain * (1 - discount) if gain > 0 else gain
    return {
        "calculator": "cgt_quick",
        "result": {
            "capital_gain": round(gain, 2),
            "discount_applies": bool(discount),
            "net_taxable_gain": round(taxable, 2),
        },
        "disclaimer": "CGT calculations are estimates based on the information you have entered. The ATO's rules are complex and individual circumstances vary. Confirm your CGT position with your accountant before lodging.",
        "stored": False,
    }


def savings_goal(payload: dict[str, Any]) -> dict[str, Any]:
    target = _num(payload, "target")
    saved = _num(payload, "saved")
    monthly = _num(payload, "monthly")
    remaining = max(0.0, target - saved)
    months = math.ceil(remaining / monthly) if monthly > 0 else None
    return {
        "calculator": "savings_goal",
        "result": {"remaining": round(remaining, 2), "months": months, "progress_percent": round((saved / target) * 100, 1) if target else 0},
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def debt_payoff(payload: dict[str, Any]) -> dict[str, Any]:
    balance = _num(payload, "balance")
    rate = _num(payload, "annual_rate") / 100.0 / 12.0
    payment = _num(payload, "monthly_payment")
    months = 0
    interest = 0.0
    while balance > 0.005 and months < 1200:
        interest_part = balance * rate
        if payment <= interest_part:
            return {"calculator": "debt_payoff", "result": {"error": "The monthly payment does not cover interest."}, "disclaimer": DISCLAIMER, "stored": False}
        balance = balance + interest_part - payment
        interest += interest_part
        months += 1
    return {
        "calculator": "debt_payoff",
        "result": {"months": months, "total_interest": round(interest, 2)},
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def compound(payload: dict[str, Any]) -> dict[str, Any]:
    principal = _num(payload, "principal")
    monthly = _num(payload, "monthly")
    rate = _num(payload, "annual_rate") / 100.0 / 12.0
    months = int(_num(payload, "years", 10) * 12)
    value = principal
    for _ in range(max(0, months)):
        value = value * (1 + rate) + monthly
    return {
        "calculator": "compound",
        "result": {"future_value": round(value, 2), "months": months},
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def currency(payload: dict[str, Any]) -> dict[str, Any]:
    amount = _num(payload, "amount")
    rate = _num(payload, "aud_per_unit")
    return {
        "calculator": "currency",
        "result": {
            "amount": amount,
            "aud_per_unit": rate,
            "aud_value": round(amount * rate, 2),
            "note": "Uses the rate you type. No live currency feed is contacted.",
        },
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


def budget_template(payload: dict[str, Any]) -> dict[str, Any]:
    income = _num(payload, "monthly_income")
    categories = payload.get("categories") or [
        "Housing", "Groceries", "Transport", "Utilities", "Insurance", "Health", "Dining", "Savings"
    ]
    share = income / max(1, len(categories))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Category", "Monthly budget (AUD)"])
    for name in categories:
        writer.writerow([name, f"{share:.2f}"])
    writer.writerow(["Income", f"{income:.2f}"])
    return {
        "calculator": "budget_template",
        "result": {"csv": buf.getvalue(), "monthly_income": income},
        "disclaimer": DISCLAIMER,
        "stored": False,
    }


CALCULATORS = {
    "loan": loan,
    "mortgage": mortgage,
    "offset": offset,
    "rent_vs_buy": rent_vs_buy,
    "stamp_duty": stamp_duty,
    "super_projection": super_projection,
    "hecs": hecs,
    "tax_bracket": tax_bracket,
    "dividend_yield": dividend_yield,
    "cgt_quick": cgt_quick,
    "savings_goal": savings_goal,
    "debt_payoff": debt_payoff,
    "compound": compound,
    "currency": currency,
    "budget_template": budget_template,
}


def list_calculators() -> list[dict[str, str]]:
    labels = {
        "loan": "Loan repayment",
        "mortgage": "Mortgage repayment",
        "offset": "Mortgage offset",
        "rent_vs_buy": "Rent vs buy",
        "stamp_duty": "Stamp duty",
        "super_projection": "Super projection",
        "hecs": "HECS repayment",
        "tax_bracket": "Tax bracket",
        "dividend_yield": "Dividend yield",
        "cgt_quick": "CGT quick estimate",
        "savings_goal": "Savings goal",
        "debt_payoff": "Debt payoff",
        "compound": "Compound interest",
        "currency": "Currency converter",
        "budget_template": "Budget template",
    }
    return [{"id": key, "label": labels[key]} for key in CALCULATORS]


def run_calculator(name: str, payload: dict[str, Any]) -> dict[str, Any]:
    fn = CALCULATORS.get(name)
    if not fn:
        raise ValueError("Unknown calculator.")
    return fn(payload or {})
