"""Pages for actual paychecks and their comparison with the estimates (FR-017, FR-018)."""

from collections.abc import Callable, Mapping
from datetime import date
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import HTMLResponse

from app.drafts import Draft, Drafts
from app.pages import go_to, templates
from core.errors import InvalidInput
from core.jobs import Job, PaymentKind
from core.money import format_euro, format_plain, parse_signed_euro
from core.months import MAX_YEAR, MIN_YEAR, Month
from core.paychecks import (
    Breakdown,
    Paycheck,
    PaymentId,
    month_overview,
    year_overview,
)
from core.pdf import PdfError
from core.ports import DataStore, PdfReader

Text = Annotated[str, Form()]
Values = Mapping[str, str]

LOST_DRAFT = "The PDF is no longer in memory. Choose it again."
MAX_PDF_BYTES = 10 * 1024 * 1024

# Form fields of the breakdown, in the order they are shown, with their names on the page.
BREAKDOWN = {
    "gross": "Gross pay",
    "bonuses": "Bonuses",
    "taxes": "Taxes",
    "contributions": "Social contributions",
    "other_deductions": "Other deductions",
}


def paycheck_pages(store: DataStore, read_pdf: PdfReader, today: Callable[[], date]) -> APIRouter:
    router = APIRouter()
    drafts = Drafts()

    def find(payment_id: PaymentId) -> Paycheck | None:
        return next((p for p in store.paychecks() if p.id == payment_id), None)

    def existing(job_id: str, month: str, kind: str) -> Paycheck:
        try:
            paycheck = find(PaymentId(job_id, Month.parse(month), PaymentKind(kind)))
        except ValueError:
            paycheck = None
        if paycheck is None:
            raise HTTPException(404, "This paycheck does not exist. It may have been deleted.")
        return paycheck

    def expected(jobs: list[Job], payment_id: PaymentId) -> int | None:
        job = next((job for job in jobs if job.id == payment_id.job_id), None)
        payments = job.expected_payments(payment_id.month) if job else ()
        return next((p.cents for p in payments if p.kind == payment_id.kind), None)

    def lost_draft(draft_id: str) -> str:
        return LOST_DRAFT if draft_id and drafts.get(draft_id) is None else ""

    def form_page(
        request: Request,
        values: Values,
        *,
        editing: Paycheck | None = None,
        draft_id: str = "",
        error: str = "",
        warnings: tuple[str, ...] = (),
    ) -> HTMLResponse:
        jobs = list(store.jobs())
        try:
            payment_id = editing.id if editing else _payment_id(values)
            estimate = expected(jobs, payment_id)
        except InvalidInput:
            estimate = None
        draft = drafts.get(draft_id)
        if draft:
            pdf_url = f"/paychecks/drafts/{draft_id}"
        elif editing and store.paycheck_pdf(editing.id):
            pdf_url = f"{_url(editing.id)}/pdf"
        else:
            pdf_url = ""
        context = {
            "url": _url(editing.id) if editing else "/paychecks",
            "draft_id": draft_id if draft else "",
            "draft": draft,
            "pdf_url": pdf_url,
            "jobs": jobs,
            "values": values,
            "editing": editing,
            "job": next((j for j in jobs if editing and j.id == editing.id.job_id), None),
            "estimate": estimate,
            "breakdown": BREAKDOWN,
            "error": error,
            "warnings": warnings,
            "confirmed": _confirmation(warnings),
        }
        status = 422 if error or warnings else 200
        return templates.TemplateResponse(request, "paycheck.html", context, status_code=status)

    @router.get("/paychecks")
    def overview(
        request: Request, year: Annotated[int | None, Query(ge=MIN_YEAR, le=MAX_YEAR)] = None
    ) -> HTMLResponse:
        jobs = store.jobs()
        current = Month.of(today())
        shown = year or current.year
        context = {
            "jobs": jobs,
            "current": current,
            "year": shown,
            "previous": shown - 1 if shown > MIN_YEAR else None,
            "next": shown + 1 if shown < MAX_YEAR else None,
            "overview": year_overview(jobs, store.paychecks(), shown, current),
        }
        return templates.TemplateResponse(request, "paychecks.html", context)

    @router.get("/paychecks/new")
    def new_paycheck(
        request: Request, job: str = "", month: str = "", kind: str = "regular", draft: str = ""
    ) -> Response:
        if not store.jobs():
            return go_to("/jobs/new")
        values = {"job": job, "month": month or str(Month.of(today())), "kind": kind}
        return form_page(request, values, draft_id=draft, error=lost_draft(draft))

    @router.post("/paychecks/drafts")
    def choose_pdf(
        request: Request,
        pdf: Annotated[UploadFile, File()],
        job: Text = "",
        month: Text = "",
        kind: Text = "regular",
    ) -> Response:
        values = {"job": job, "month": month, "kind": kind}
        try:
            draft_id = drafts.add(_draft(pdf, read_pdf))
        except InvalidInput as error:
            return form_page(request, values, error=str(error))
        return go_to(f"/paychecks/new?{urlencode(values | {'draft': draft_id})}")

    @router.get("/paychecks/drafts/{draft_id}")
    def draft_pdf(draft_id: str) -> Response:
        draft = drafts.get(draft_id)
        if draft is None:
            raise HTTPException(404, LOST_DRAFT)
        return _pdf_response(draft.pdf)

    @router.post("/paychecks")
    def add_paycheck(
        request: Request,
        job: Text = "",
        month: Text = "",
        kind: Text = "",
        net: Text = "",
        gross: Text = "",
        bonuses: Text = "",
        taxes: Text = "",
        contributions: Text = "",
        other_deductions: Text = "",
        confirmed: Text = "",
        draft: Text = "",
    ) -> Response:
        figures = _figures(net, gross, bonuses, taxes, contributions, other_deductions)
        values = {"job": job, "month": month, "kind": kind} | figures
        try:
            if lost := lost_draft(draft):
                raise InvalidInput(lost)
            if job not in {known.id for known in store.jobs()}:
                raise InvalidInput("Choose the job this paycheck belongs to.")
            payment_id = _payment_id(values)
            if payment_id.month > Month.of(today()):
                raise InvalidInput("This month is still to come, so it cannot have a paycheck yet.")
            paycheck = _paycheck(payment_id, figures)
        except InvalidInput as error:
            return form_page(request, values, draft_id=draft, error=str(error))
        warnings = _gap_warning(paycheck)
        if old := find(payment_id):
            what = "it and its PDF" if store.paycheck_pdf(payment_id) else "it"
            warnings += (
                f"You already added this payment for {payment_id.month.label}, "
                f"with net pay of {format_euro(old.net)}. Saving replaces {what}.",
            )
        if warnings and confirmed != _confirmation(warnings):
            return form_page(request, values, draft_id=draft, warnings=warnings)
        chosen = drafts.get(draft)
        store.save_paycheck(paycheck, chosen.pdf if chosen else None)
        drafts.remove(draft)
        return go_to(f"/paychecks?year={payment_id.month.year}")

    @router.get("/paychecks/{job_id}/{month}/{kind}")
    def show_paycheck(
        request: Request, job_id: str, month: str, kind: str, draft: str = ""
    ) -> HTMLResponse:
        paycheck = existing(job_id, month, kind)
        return form_page(
            request,
            _values(paycheck),
            editing=paycheck,
            draft_id=draft,
            error=lost_draft(draft),
        )

    @router.post("/paychecks/{job_id}/{month}/{kind}/drafts")
    def choose_other_pdf(
        request: Request,
        job_id: str,
        month: str,
        kind: str,
        pdf: Annotated[UploadFile, File()],
    ) -> Response:
        paycheck = existing(job_id, month, kind)
        try:
            draft_id = drafts.add(_draft(pdf, read_pdf))
        except InvalidInput as error:
            return form_page(request, _values(paycheck), editing=paycheck, error=str(error))
        return go_to(f"{_url(paycheck.id)}?draft={draft_id}")

    @router.get("/paychecks/{job_id}/{month}/{kind}/pdf")
    def saved_pdf(job_id: str, month: str, kind: str) -> Response:
        pdf = store.paycheck_pdf(existing(job_id, month, kind).id)
        if pdf is None:
            raise HTTPException(404, "No PDF was kept with this paycheck.")
        return _pdf_response(pdf)

    @router.post("/paychecks/{job_id}/{month}/{kind}")
    def change_paycheck(
        request: Request,
        job_id: str,
        month: str,
        kind: str,
        net: Text = "",
        gross: Text = "",
        bonuses: Text = "",
        taxes: Text = "",
        contributions: Text = "",
        other_deductions: Text = "",
        confirmed: Text = "",
        draft: Text = "",
    ) -> Response:
        old = existing(job_id, month, kind)
        figures = _figures(net, gross, bonuses, taxes, contributions, other_deductions)
        try:
            if lost := lost_draft(draft):
                raise InvalidInput(lost)
            paycheck = _paycheck(old.id, figures)
        except InvalidInput as error:
            return form_page(request, figures, editing=old, draft_id=draft, error=str(error))
        warnings = _gap_warning(paycheck)
        if warnings and confirmed != _confirmation(warnings):
            return form_page(request, figures, editing=old, draft_id=draft, warnings=warnings)
        chosen = drafts.get(draft)
        store.save_paycheck(paycheck, chosen.pdf if chosen else store.paycheck_pdf(old.id))
        drafts.remove(draft)
        return go_to(f"/paychecks?year={old.id.month.year}")

    @router.post("/paychecks/{job_id}/{month}/{kind}/remove")
    def remove_paycheck(job_id: str, month: str, kind: str) -> Response:
        paycheck = existing(job_id, month, kind)
        store.delete_paycheck(paycheck.id)
        return go_to(f"/paychecks?year={paycheck.id.month.year}")

    @router.get("/")
    def home(request: Request) -> HTMLResponse:
        jobs = store.jobs()
        current = Month.of(today())
        context = {
            "data": store.info(),
            "jobs": jobs,
            "overview": month_overview(jobs, store.paychecks(), current, current),
        }
        return templates.TemplateResponse(request, "home.html", context)

    return router


def _draft(upload: UploadFile, read_pdf: PdfReader) -> Draft:
    pdf = upload.file.read(MAX_PDF_BYTES + 1)
    if len(pdf) > MAX_PDF_BYTES:
        raise InvalidInput("This file is larger than 10 MB.")
    if not pdf.startswith(b"%PDF-"):
        raise InvalidInput("Choose a PDF file.")
    try:
        read_pdf(pdf)
    except PdfError as error:
        return Draft(pdf, f"{error} Type the figures in.")
    return Draft(pdf, "The app does not know the layout of this paycheck yet. Type the figures in.")


def _pdf_response(pdf: bytes) -> Response:
    headers = {"Content-Disposition": "inline", "Cache-Control": "no-store"}
    return Response(pdf, media_type="application/pdf", headers=headers)


def _url(payment_id: PaymentId) -> str:
    return f"/paychecks/{payment_id.job_id}/{payment_id.month}/{payment_id.kind.value}"


def _payment_id(values: Values) -> PaymentId:
    try:
        kind = PaymentKind(values["kind"])
    except ValueError:
        raise InvalidInput("Choose which payment this is.") from None
    return PaymentId(values["job"], Month.parse(values["month"]), kind)


def _figures(
    net: str, gross: str, bonuses: str, taxes: str, contributions: str, other_deductions: str
) -> dict[str, str]:
    return {
        "net": net,
        "gross": gross,
        "bonuses": bonuses,
        "taxes": taxes,
        "contributions": contributions,
        "other_deductions": other_deductions,
    }


def _paycheck(payment_id: PaymentId, figures: Values) -> Paycheck:
    net = _amount("Net pay", figures["net"])
    if not any(figures[field].strip() for field in BREAKDOWN):
        return Paycheck(payment_id, net)
    if not figures["gross"].strip():
        raise InvalidInput("Enter the gross pay too, or leave the whole breakdown empty.")
    amounts = {
        field: _amount(label, figures[field]) if figures[field].strip() else 0
        for field, label in BREAKDOWN.items()
    }
    return Paycheck(payment_id, net, Breakdown(**amounts))


def _amount(label: str, text: str) -> int:
    try:
        return parse_signed_euro(text)
    except InvalidInput as error:
        raise InvalidInput(f"{label}: {error}") from error


def _gap_warning(paycheck: Paycheck) -> tuple[str, ...]:
    if paycheck.breakdown is None or paycheck.gap == 0:
        return ()
    return (
        f"The figures do not add up: gross pay minus deductions is "
        f"{format_euro(paycheck.breakdown.net)}, but the net pay is {format_euro(paycheck.net)}, "
        f"a difference of {format_euro(paycheck.gap)}.",
    )


def _confirmation(warnings: tuple[str, ...]) -> str:
    """Sent back with the form, so that only the warnings that were shown are accepted."""
    return " ".join(warnings)


def _values(paycheck: Paycheck) -> Values:
    values = {"net": format_plain(paycheck.net)}
    if parts := paycheck.breakdown:
        values |= {field: format_plain(getattr(parts, field)) for field in BREAKDOWN}
    return values
