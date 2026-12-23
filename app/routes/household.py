"""Household module routes for the Round 1 gap work."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.clock import sydney_clock
from app.services import calculators, household, sms_drafts, vault
from app.services.feedback import save_feedback
from app.services.privacy_data import delete_everything, export_everything
from app.services.statement_import import last_import_change, list_import_history

router = APIRouter(prefix="/personal-finance", tags=["household"])


class BudgetLine(BaseModel):
    category: str
    monthly_amount: float


class GoalIn(BaseModel):
    name: str
    target_amount: float
    saved_amount: float = 0
    target_date: str | None = None


class LotIn(BaseModel):
    asset_name: str
    asset_class: str = "ASX shares"
    acquired_on: str
    quantity: float
    cost_base: float
    current_price: float = 0
    franking_percent: float = 0


class CgtIn(BaseModel):
    asset_name: str
    quantity: float
    proceeds: float
    disposed_on: str
    method: str = "FIFO"
    specific_ids: list[int] | None = None


class SuperIn(BaseModel):
    fund_name: str
    member_number: str = ""
    balance: float = 0
    investment_option: str = ""
    fee_percent: float = 0
    employer_rate: float = 12
    insurance_note: str = ""


class HecsIn(BaseModel):
    balance: float
    income: float


class PolicyIn(BaseModel):
    kind: str
    provider: str
    policy_number: str = ""
    renewal_date: str
    annual_premium: float = 0
    coverage_amount: float = 0
    excess: float = 0


class TaxIn(BaseModel):
    salary: float = 0
    dividends: float = 0
    franking_credits: float = 0
    rental_income: float = 0
    capital_gains: float = 0
    other_income: float = 0
    deductions: float = 0
    payg_withheld: float = 0
    private_health: bool = False


class CalcIn(BaseModel):
    payload: dict[str, Any] = {}


class VaultIn(BaseModel):
    password: str
    payload: dict[str, Any] | None = None


class NoteIn(BaseModel):
    note: str = ""
    title: str = ""
    detail: str = ""
    pattern: str = ""
    category: str = ""
    name: str = ""
    annual_amount: float = 0
    saved_amount: float = 0
    upload_id: int | None = None
    transaction_id: int | None = None


@router.get("/clock")
def clock():
    return sydney_clock()


class FeedbackIn(BaseModel):
    kind: str = "feedback"
    message: str = ""
    contact: str = ""


@router.post("/feedback")
def feedback(body: FeedbackIn):
    try:
        return save_feedback(body.kind, body.message, body.contact)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/import/history")
def import_history():
    return list_import_history()


@router.get("/import/last-change")
def import_last_change():
    return last_import_change()


@router.get("/export-all")
def export_all():
    from fastapi.responses import Response

    payload, filename = export_everything()
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


class DeleteAllIn(BaseModel):
    confirm: str = ""


@router.post("/delete-all")
def delete_all(body: DeleteAllIn):
    try:
        return delete_everything(body.confirm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/budget")
def get_budget(month: str | None = None):
    household.init_household()
    return household.budget_vs_actual(month)


@router.post("/budget")
def post_budget(body: BudgetLine):
    return household.set_budget_line(body.category, body.monthly_amount)


@router.get("/budget/suggest")
def suggest_budget():
    return household.suggest_budget()


@router.get("/goals/progress")
def goals_progress():
    return household.goals_progress()


@router.post("/goals")
def create_goal(body: GoalIn):
    return household.add_goal(body.name, body.target_amount, body.saved_amount, body.target_date)


@router.get("/portfolio")
def get_portfolio():
    household.init_household()
    return household.portfolio()


@router.post("/portfolio/lots")
def add_lot(body: LotIn):
    return household.add_lot(body.model_dump())


@router.post("/cgt/wizard")
def cgt_wizard(body: CgtIn):
    try:
        return household.cgt_wizard(body.asset_name, body.quantity, body.proceeds, body.disposed_on, body.specific_ids)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class LossIn(BaseModel):
    tax_year: str
    amount: float
    note: str = ""


@router.post("/cgt/losses")
def cgt_losses(body: LossIn):
    return household.add_capital_loss(body.tax_year, body.amount, body.note)


@router.post("/cgt/dispose")
def cgt_dispose(body: CgtIn):
    try:
        return household.record_disposal(body.asset_name, body.quantity, body.proceeds, body.disposed_on, body.method)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/super")
def get_super():
    household.init_household()
    return household.super_intelligence()


@router.post("/super")
def add_super(body: SuperIn):
    return household.add_super_fund(body.model_dump())


@router.post("/hecs")
def set_hecs(body: HecsIn):
    return household.set_hecs(body.balance, body.income)


@router.post("/tax/estimate")
def tax_estimate(body: TaxIn):
    return household.tax_estimate(body.model_dump())


@router.get("/insurance")
def get_insurance():
    household.init_household()
    return household.insurance_tracker()


@router.post("/insurance")
def add_insurance(body: PolicyIn):
    return household.add_policy(body.model_dump())


@router.get("/net-worth")
def get_net_worth():
    household.init_household()
    return household.net_worth()


@router.post("/net-worth/snapshot")
def snap_net_worth():
    return household.snapshot_net_worth()


@router.get("/debt/strategies")
def debt_strategies():
    return household.debt_strategies()


@router.get("/calculators")
def list_calculators():
    return {"calculators": calculators.list_calculators(), "stored": False}


@router.post("/calculators/{name}")
def run_calculator(name: str, body: CalcIn):
    try:
        return calculators.run_calculator(name, body.payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/vault")
def vault_status():
    return vault.vault_status()


@router.post("/vault/setup")
def vault_setup(body: VaultIn):
    try:
        return vault.setup_vault(body.password, body.payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/vault/unlock")
def vault_unlock(body: VaultIn):
    try:
        return vault.unlock_vault(body.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/vault/lock")
def vault_lock():
    return vault.lock_vault()


@router.post("/session-only")
def session_only(enabled: bool = True):
    result = vault.set_session_only(enabled)
    result["note"] = ("Session-only mode starts at the next launch: changes made while it is on are discarded when the app stops."
                     if enabled else "Session-only mode is off from the next launch.")
    return result


class RecordsPassword(BaseModel):
    password: str


def _guard(fn, *args):
    try:
        return fn(*args)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/vault/records/enable")
def records_enable(body: RecordsPassword):
    return _guard(vault.enable_db_encryption, body.password)


@router.post("/vault/records/unlock")
def records_unlock(body: RecordsPassword):
    result = _guard(vault.unlock_db, body.password)
    import server
    server.finish_startup_once()
    return result


@router.post("/vault/records/lock")
def records_lock():
    return _guard(vault.lock_records)


@router.post("/vault/records/disable")
def records_disable(body: RecordsPassword):
    return _guard(vault.disable_db_encryption, body.password)


@router.get("/reports/named")
def named_reports():
    household.init_household()
    return household.named_reports()


@router.get("/reports/named/{report_id}")
def named_report(report_id: str):
    reports = household.named_reports()
    mapping = {
        "forecast-report": reports["forecast"],
        "subscription-report": reports["subscriptions"],
        "renewals-report": reports["bills_and_renewals"],
        "evidence-report": reports["evidence"],
        "refunds-report": reports["refunds"],
        "spending-change-report": reports["spending_change"],
        "data-quality-report": reports["data_quality"],
        "monthly-story": {"ready": True},
    }
    if report_id not in mapping:
        raise HTTPException(status_code=404, detail="Unknown report.")
    return {"report": report_id, "data": mapping[report_id], "preview": False}


@router.get("/modules/{name}")
def module_view(name: str):
    household.init_household()
    views = {
        "run-rate": household.monthly_run_rate,
        "changed": household.what_changed,
        "review-later": lambda: {"items": household._rows("SELECT * FROM review_later ORDER BY id DESC")},
        "focus": household.focus_prompt,
        "sinking-funds": household.sinking_funds,
        "cancellation": household.cancellation_finder,
        "renewals": household.renewal_centre,
        "disputes": household.dispute_pack,
        "money-memory": lambda: {"notes": household._rows("SELECT * FROM money_memory ORDER BY id DESC")},
        "rules": lambda: {"rules": household._rows("SELECT * FROM money_rules ORDER BY id")},
        "receipt-matcher": household.receipt_matcher,
        "evidence-gaps": household.evidence_gaps,
        "tax-pack": household.tax_evidence_pack,
        "today": household.overview_today,
        "data-quality": household.data_quality,
    }
    fn = views.get(name)
    if not fn:
        raise HTTPException(status_code=404, detail="Unknown module.")
    return fn()


@router.post("/memory")
def memory(body: NoteIn):
    return household.add_memory(body.note or body.title)


@router.post("/rules")
def rules(body: NoteIn):
    return household.add_rule(body.pattern, body.category)


@router.post("/review-later")
def review_later(body: NoteIn):
    return household.park_review(body.title or body.note, body.detail)


@router.post("/sinking-funds")
def sinking(body: NoteIn):
    return household.add_sinking_fund(body.name, body.annual_amount, body.saved_amount)


@router.post("/receipt-links")
def receipt_links(body: NoteIn):
    if not body.upload_id or not body.transaction_id:
        raise HTTPException(status_code=400, detail="Choose a receipt and a transaction.")
    return household.confirm_receipt_link(body.upload_id, body.transaction_id, body.note)


class SmsIn(BaseModel):
    body: str = ""
    recipient: str = ""


@router.get("/sms/drafts")
def sms_list():
    return sms_drafts.list_drafts()


@router.post("/sms/drafts")
def sms_add(body: SmsIn):
    try:
        return sms_drafts.add_draft(body.body, body.recipient)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/sms/prepare-bills")
def sms_prepare():
    return sms_drafts.prepare_bill_reminders()


@router.post("/sms/drafts/{draft_id}/approve")
def sms_approve(draft_id: int):
    return sms_drafts.approve_draft(draft_id)


@router.delete("/sms/drafts/{draft_id}")
def sms_delete(draft_id: int):
    return sms_drafts.delete_draft(draft_id)


@router.post("/sms/drafts/{draft_id}/send")
def sms_send(draft_id: int):
    try:
        return sms_drafts.send_draft(draft_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
