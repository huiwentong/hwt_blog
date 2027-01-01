"""Date-based archive of standalone Focus pages."""
import hashlib
import hmac
import os
from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FocusPage
from app.seo import report_document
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


@router.api_route("/{page_id}", methods=["GET", "HEAD"], response_class=RedirectResponse,
                  status_code=301, include_in_schema=False)
def legacy_focus(page_id: int):
    return RedirectResponse(f"/focus/{page_id}", status_code=301)


def view_focus(page_id: int, request: Request, db: Session = Depends(get_db)):
    page = db.get(FocusPage, page_id) if 0 < page_id < 2**63 else None
    if not page:
        raise HTTPException(404, "Focus page not found")
    html = report_document(page.content, f"/focus/{page_id}", page.title or "社会关注", page.report_date.isoformat())
    response = HTMLResponse(html, headers={
        "Content-Security-Policy": "sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox allow-downloads",
        "Cache-Control": "no-store",
    })
    if request.scope.get("method") != "HEAD":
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
