"""Input and output contracts shared by adapters and graph nodes."""

from typing import Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field

Slot = Literal["09:00", "11:00", "14:00", "16:00"]
SLOTS = ("09:00", "11:00", "14:00", "16:00")


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    visit_id: str = Field(min_length=1, max_length=64)
    event_id: str = Field(min_length=1, max_length=100)
    key: str | None = Field(default=None, max_length=10)
    reply: str = Field(default="", max_length=4000)


class Details(BaseModel):
    """A language model can describe text. It cannot authorize a booking."""

    model_config = ConfigDict(extra="forbid")
    problem: str | None
    landmark: str | None
    preferred_slot: Slot | None
    availability: Literal["available", "absent", "unclear"]
    urgent: bool
    opt_out: bool
    question: str | None


class State(TypedDict, total=False):
    call: dict
    route: list[str]
    conversation: list[dict]
    disposition: str
    detail: dict | None
    faq: dict | None
    result: dict


REASONS = {
    "confirmed": "Customer confirmed complete details and an exact available slot.",
    "rescheduled": "Moved to the requested available slot in a single transaction.",
    "cancelled": "Customer cancelled; eligible waiting customers considered for the freed slot.",
    "invalid_key": "Key is outside 1–3. No dispatch or silent cancellation.",
    "no_answer": "No answer; retain the reservation without authorizing dispatch.",
    "absent": "Latest reply says the customer will not be available; an earlier key is not enough.",
    "unclear": "An exact slot, appliance problem or landmark is missing or ambiguous.",
    "slot_full": "Requested technician slot is occupied; retain the original reservation.",
    "urgent": "Reported safety concern requires human review; do not troubleshoot or dispatch.",
    "unknown_answer": "No supported source answers this question; no price or policy invented.",
    "opt_out": "Stop future contact. Staff must review the existing appointment separately.",
    "suppressed": "Prior do-not-call request; no new outbound interaction.",
    "closed": "This visit no longer holds a reservation; do not automatically reopen it.",
    "extractor_error": "Structured extraction failed; hold the appointment for review.",
}
HUMAN = {
    "invalid_key",
    "no_answer",
    "absent",
    "unclear",
    "slot_full",
    "urgent",
    "unknown_answer",
    "opt_out",
    "extractor_error",
}
