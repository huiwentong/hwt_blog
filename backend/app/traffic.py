import hashlib
import re
import secrets

from fastapi import Request, Response
from sqlalchemy import update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.models import FocusPage, SiteTraffic, SiteVisitor

VISITOR_COOKIE = "hwt_visitor"


def record_visit(db: Session, request: Request, response: Response, *, focus_id: int | None = None):
    """Count one page view, including an optional report, in the same transaction."""
    if any("prefetch" in request.headers.get(name, "").lower() for name in ("purpose", "sec-purpose")):
        return

    token = request.cookies.get(VISITOR_COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        token = secrets.token_hex(16)
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    # Only the first insert for a browser increments the visitor total.
    new_visitor = db.execute(
        insert(SiteVisitor).values(token_hash=token_hash).on_conflict_do_nothing()
    ).rowcount
    db.execute(
        insert(SiteTraffic).values(id=1, total_visitors=new_visitor, total_visits=1)
        .on_conflict_do_update(index_elements=[SiteTraffic.id], set_={
            "total_visitors": SiteTraffic.total_visitors + new_visitor,
            "total_visits": SiteTraffic.total_visits + 1,
        })
    )
    if focus_id is not None:
        db.execute(
            update(FocusPage).where(FocusPage.id == focus_id).values(views=FocusPage.views + 1)
        )
    db.commit()

    response.set_cookie(
        VISITOR_COOKIE, token, max_age=365 * 24 * 60 * 60, path="/api",
        httponly=True, samesite="lax",
        secure=request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https",
    )
