"""Maga port E04/B23: the family adds or edits a medicine reminder for the parent, and sees
the list of medicines saved on her phone (names, times, purpose; never doses or notes).

The server is a relay only: the reminder waits on the household until the phone's next
poke/poll, which hands it over once and clears it. The phone saves it as a FAMILY reminder,
which rings only while medicine_from_family is ON there. No event or log line carries the label.
"""

from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.companion.family.core import (
    household_by_id,
    household_by_install,
    require_member,
    require_valid_caregiver,
)
from app.companion.sensitive import contains_sensitive
from app.core.auth import get_current_install_id
from app.db.database import get_db
from app.db.models import FamilyHouseholdRow

router = APIRouter(prefix="/family", tags=["family"])

MAX_PENDING = 10
MAX_LIST = 50
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
Purpose = Literal["bp", "sugar", "thyroid", "heart", "pain", "other"]


def _clean_label(value: str) -> str:
    value = value.strip()
    if not value or contains_sensitive(value):
        raise ValueError("label must be a medicine name, without numbers like OTPs")
    return value


def _clean_times(value: list[str]) -> list[str]:
    if any(not _HHMM.match(t) for t in value):
        raise ValueError("times must be HH:MM")
    return sorted(set(value))


class MedicineIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^fam_[a-z0-9]{4,24}$")
    label: str = Field(min_length=1, max_length=40)
    times: list[str] = Field(min_length=1, max_length=6)
    days: list[int] | None = Field(default=None, min_length=1, max_length=7)
    purpose: Purpose | None = None

    @field_validator("label")
    @classmethod
    def _label(cls, value: str) -> str:
        return _clean_label(value)

    @field_validator("times")
    @classmethod
    def _times(cls, value: list[str]) -> list[str]:
        return _clean_times(value)

    @field_validator("days")
    @classmethod
    def _days(cls, value: list[int] | None) -> list[int] | None:
        if value is not None and any(d < 1 or d > 7 for d in value):
            raise ValueError("days are 1 (Monday) to 7 (Sunday)")
        return sorted(set(value)) if value is not None else None


@router.post("/{family_id}/medicine")
async def queue_medicine(
    family_id: str,
    body: MedicineIn,
    x_caregiver_token: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> dict[str, bool]:
    row = require_valid_caregiver(await household_by_id(db, family_id), x_caregiver_token)
    pending = list(row.pending_medicines or [])
    if len(pending) >= MAX_PENDING:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Wait for the phone to collect the reminders already sent",
        )
    item = body.model_dump(exclude_none=True)
    item.setdefault("id", f"fam_{secrets.token_hex(6)}")
    row.pending_medicines = [*pending, item]  # a new list, so the JSON column is marked dirty
    await db.commit()
    return {"queued": True}


def take_pending(row: FamilyHouseholdRow) -> list[dict[str, Any]] | None:
    """For poke/poll: hand the queued reminders over once and clear them."""
    items = row.pending_medicines
    if not items:
        return None
    row.pending_medicines = None
    return list(items)


class PhoneMedicine(BaseModel):
    """One reminder saved on her phone, as the medicine list shows it. No doses, no notes."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    label: str = Field(min_length=1, max_length=40)
    times: list[str] = Field(default_factory=list, max_length=6)
    purpose: Purpose | None = None
    source: Literal["local", "family"] = "local"
    active: bool = True

    @field_validator("label")
    @classmethod
    def _label(cls, value: str) -> str:
        return _clean_label(value)

    @field_validator("times")
    @classmethod
    def _times(cls, value: list[str]) -> list[str]:
        return _clean_times(value)


class MedicineListIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medicines: list[PhoneMedicine] = Field(default_factory=list, max_length=MAX_LIST)


@router.post("/phone/medicines")
async def report_medicines(
    body: MedicineListIn,
    install_id: Annotated[str, Depends(get_current_install_id)],
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> dict[str, int]:
    """The phone sends its whole list (a snapshot); the previous one is replaced."""
    row = await household_by_install(db, install_id)
    if row is None or not row.consent_family_status:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not paired")
    row.medicine_list = {
        "items": [m.model_dump() for m in body.medicines],
        "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    await db.commit()
    return {"saved": len(body.medicines)}


def _saved_items(row: FamilyHouseholdRow) -> tuple[list[dict[str, Any]], str | None]:
    saved = row.medicine_list or {}
    items: list[dict[str, Any]] = []
    for raw in saved.get("items") or []:
        try:
            items.append(PhoneMedicine.model_validate(raw).model_dump())
        except ValidationError:
            continue  # an old or damaged entry is left out, not shown half-read
    return items, saved.get("updated_at")


@router.get("/{family_id}/medicines")
async def list_medicines(
    family_id: str,
    x_caregiver_token: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),  # noqa: B008
) -> dict[str, Any]:
    """Her phone's medicine list, plus what the family sent that the phone has not collected."""
    row, _ = require_member(await household_by_id(db, family_id), x_caregiver_token)
    items, updated = _saved_items(row)
    on_phone = {m["id"] for m in items}
    waiting = [
        {k: m[k] for k in ("id", "label", "times", "purpose") if k in m}
        for m in (row.pending_medicines or [])
        if m.get("id") not in on_phone
    ]
    items.sort(key=lambda m: (not m["active"], (m["times"] or ["99:99"])[0], m["label"].lower()))
    return {"medicines": items, "waiting": waiting, "updated_at": updated}
