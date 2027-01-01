"""Date-based archive of standalone Focus pages."""
import hashlib
import hmac
import os
import re
from datetime import date
from html import escape

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FocusPage
from app.traffic import record_visit

router = APIRouter(prefix="/focus", tags=["focus"])

# Only the verifier is deployed. Manager keeps the random publishing token locally.
TOKEN_DIGEST = os.getenv(
    "HWT_FOCUS_TOKEN_SHA256",
    "3a1123fc6480fe2f923b7e0490ebd08e546cc0099d9864b9a9b539bfa7d7a29c",
)


def require_publisher(authorization: str = Header("")):
    token = authorization.removeprefix("Bearer ")
    if not authorization.startswith("Bearer ") or not token or not hmac.compare_digest(
        hashlib.sha256(token.encode()).hexdigest(), TOKEN_DIGEST
    ):
        raise HTTPException(403, "Focus publishing token required")


class FocusSummary(BaseModel):
    id: int
    report_date: date
    title: str
    views: int


class FocusCreate(BaseModel):
    report_date: date
    title: str = Field(default="", max_length=200)
    content: str = Field(min_length=1, max_length=10_000_000)


@router.get("", response_model=list[FocusSummary])
def list_focus(db: Session = Depends(get_db)):
    return db.query(FocusPage.id, FocusPage.report_date, FocusPage.title, FocusPage.views).order_by(
        FocusPage.report_date.desc(), FocusPage.id.desc()
    ).all()


@router.post("", response_model=FocusSummary, status_code=201, dependencies=[Depends(require_publisher)])
def create_focus(payload: FocusCreate, db: Session = Depends(get_db)):
    if not payload.content.strip():
        raise HTTPException(422, "Empty HTML")
    page = FocusPage(report_date=payload.report_date, title=payload.title.strip(), content=payload.content)
    db.add(page)
    db.commit()
    return page


@router.get("/{page_id}", response_class=HTMLResponse)
def view_focus(page_id: int, request: Request, db: Session = Depends(get_db)):
    page = db.get(FocusPage, page_id)
    if not page:
        raise HTTPException(404, "Focus page not found")
    title = f"{page.report_date.isoformat()} · {escape(page.title or '社会关注')}"
    # Retarget the header of legacy reports without rewriting archived content.
    html = re.sub(
        r'<a class="brand" href="#top">(?=HWT<span>(?:DAILY|WEEKLY)</span></a>)',
        '<a class="brand" href="https://hwthuiwentong.com/#focus" aria-label="返回博客社会关注">',
        page.content, count=1,
    )
    head = re.search(r"<head\b[^>]*>(.*?)</head\s*>", html, re.I | re.S)
    if head:
        label = f"<title>{title}</title>"
        inner, replaced = re.subn(
            r"<title\b[^>]*>.*?</title\s*>", lambda _: label, head[1], count=1, flags=re.I | re.S,
        )
        html = html[:head.start(1)] + inner + ("" if replaced else label) + html[head.end(1):]
    response = HTMLResponse(html, headers={
        "Content-Security-Policy": "sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox allow-downloads",
        "Cache-Control": "no-store",
    })
    record_visit(db, request, response, focus_id=page_id)
    return response


@router.delete("/{page_id}", dependencies=[Depends(require_publisher)])
def delete_focus(page_id: int, db: Session = Depends(get_db)):
    page = db.get(FocusPage, page_id)
    if not page:
        raise HTTPException(404, "Focus page not found")
    db.delete(page)
    db.commit()
    return {"ok": True}
