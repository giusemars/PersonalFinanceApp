"""Pages for jobs and their expected pay (FR-016, FR-019)."""

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from app.pages import go_to, templates
from core.errors import InvalidInput
from core.jobs import Job, Pay, ThirteenthPayment
from core.money import format_plain, parse_euro
from core.months import Month
from core.ports import DataStore

Text = Annotated[str, Form()]
Values = Mapping[str, str]


def job_pages(store: DataStore, today: Callable[[], date]) -> APIRouter:
    router = APIRouter()

    def find(job_id: str) -> Job:
        for job in store.jobs():
            if job.id == job_id:
                return job
        raise HTTPException(404, "This job does not exist. It may have been deleted.")

    def new_job_page(request: Request, values: Values, error: str = "") -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "job_new.html",
            {"values": values, "error": error},
            status_code=422 if error else 200,
        )

    def job_page(
        request: Request,
        job: Job,
        *,
        details: Values | None = None,
        pay: Values | None = None,
        details_error: str = "",
        pay_error: str = "",
    ) -> HTMLResponse:
        current = Month.of(today())
        context = {
            "job": job,
            "paycheck_count": sum(p.id.job_id == job.id for p in store.paychecks()),
            "current_pay": job.pay_in(current),
            "details": details or _details_values(job),
            "values": pay or _pay_values(job, current),
            "details_error": details_error,
            "pay_error": pay_error,
        }
        status = 422 if details_error or pay_error else 200
        return templates.TemplateResponse(request, "job.html", context, status_code=status)

    @router.get("/jobs/new")
    def new_job(request: Request) -> HTMLResponse:
        values = {"first": str(Month.of(today())), "period": "no-end", "unit": "years"}
        return new_job_page(request, values)

    @router.post("/jobs")
    def add_job(
        request: Request,
        name: Text = "",
        amount: Text = "",
        first: Text = "",
        period: Text = "",
        length: Text = "",
        unit: Text = "",
        has_thirteenth: Text = "",
        thirteenth_month: Text = "",
        thirteenth_amount: Text = "",
        no_pdfs: Text = "",
    ) -> Response:
        values = {
            "name": name,
            "amount": amount,
            "first": first,
            "period": period,
            "length": length,
            "unit": unit,
            "has_thirteenth": has_thirteenth,
            "thirteenth_month": thirteenth_month,
            "thirteenth_amount": thirteenth_amount,
            "no_pdfs": no_pdfs,
        }
        try:
            job = Job.create(
                name,
                Month.parse(first),
                _length(period, length, unit),
                parse_euro(amount),
                _thirteenth(has_thirteenth, thirteenth_month, thirteenth_amount),
                has_pdfs=not no_pdfs,
            )
        except InvalidInput as error:
            return new_job_page(request, values, str(error))
        store.save_job(job)
        return go_to("/paychecks")

    @router.get("/jobs/{job_id}")
    def show_job(request: Request, job_id: str) -> HTMLResponse:
        return job_page(request, find(job_id))

    @router.post("/jobs/{job_id}")
    def change_details(
        request: Request,
        job_id: str,
        name: Text = "",
        first: Text = "",
        last: Text = "",
        no_pdfs: Text = "",
    ) -> Response:
        job = find(job_id)
        try:
            changed = job.with_details(
                name, Month.parse(first), Month.parse(last) if last.strip() else None
            )
        except InvalidInput as error:
            details = {"name": name, "first": first, "last": last, "no_pdfs": no_pdfs}
            return job_page(request, job, details=details, details_error=str(error))
        store.save_job(replace(changed, has_pdfs=not no_pdfs))
        return go_to(f"/jobs/{job_id}")

    @router.post("/jobs/{job_id}/pay")
    def change_pay(
        request: Request,
        job_id: str,
        start: Text = "",
        amount: Text = "",
        has_thirteenth: Text = "",
        thirteenth_month: Text = "",
        thirteenth_amount: Text = "",
    ) -> Response:
        job = find(job_id)
        try:
            thirteenth = _thirteenth(has_thirteenth, thirteenth_month, thirteenth_amount)
            changed = job.with_pay(Pay(Month.parse(start), parse_euro(amount), thirteenth))
        except InvalidInput as error:
            pay = {
                "start": start,
                "amount": amount,
                "has_thirteenth": has_thirteenth,
                "thirteenth_month": thirteenth_month,
                "thirteenth_amount": thirteenth_amount,
            }
            return job_page(request, job, pay=pay, pay_error=str(error))
        store.save_job(changed)
        return go_to(f"/jobs/{job_id}")

    @router.post("/jobs/{job_id}/pay/{start}/remove")
    def remove_pay(request: Request, job_id: str, start: str) -> Response:
        job = find(job_id)
        try:
            changed = job.without_pay(Month.parse(start))
        except InvalidInput as error:
            return job_page(request, job, pay_error=str(error))
        store.save_job(changed)
        return go_to(f"/jobs/{job_id}")

    @router.post("/jobs/{job_id}/delete")
    def delete_job(job_id: str) -> Response:
        store.delete_job(job_id)
        return go_to("/paychecks")

    return router


def _length(period: str, length: str, unit: str) -> int | None:
    """Read how many months a job lasts, or None if it has no end."""
    if period == "no-end":
        return None
    if period == "once":
        return 1
    if period != "fixed" or unit not in {"months", "years"}:
        raise InvalidInput("Choose how long the job lasts.")
    digits = length.strip()
    if not (digits.isascii() and digits.isdecimal() and len(digits) <= 4 and int(digits) > 0):
        raise InvalidInput("Enter how long the job lasts as a whole number, such as 3.")
    return int(digits) * (12 if unit == "years" else 1)


def _thirteenth(chosen: str, month: str, amount: str) -> ThirteenthPayment | None:
    if not chosen:
        return None
    if month not in {str(number) for number in range(1, 13)}:
        raise InvalidInput("Choose the month of the 13th payment.")
    try:
        return ThirteenthPayment(int(month), parse_euro(amount))
    except InvalidInput as error:
        raise InvalidInput(f"13th payment: {error}") from error


def _details_values(job: Job) -> Values:
    return {
        "name": job.name,
        "first": str(job.first),
        "last": str(job.last or ""),
        "no_pdfs": "" if job.has_pdfs else "yes",
    }


def _pay_values(job: Job, current: Month) -> Values:
    """Start the form from the pay in force now, or the nearest month the job covers."""
    start = max(current, job.first)
    if job.last is not None:
        start = min(start, job.last)
    pay = job.pay_in(start) or job.pay[-1]
    values = {"start": str(start), "amount": format_plain(pay.cents)}
    if pay.thirteenth:
        values |= {
            "has_thirteenth": "yes",
            "thirteenth_month": str(pay.thirteenth.month_number),
            "thirteenth_amount": format_plain(pay.thirteenth.cents),
        }
    return values
