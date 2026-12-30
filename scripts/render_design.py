"""Optional maintenance tool: render the one-page PDF using ReportLab (not a runtime dependency)."""

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

out = Path(__file__).resolve().parents[1] / "docs/integration-design.pdf"
c = Canvas(str(out), pagesize=letter)
c.setTitle("RepairDesk | Booking integration design")
c.setAuthor("RepairDesk")


def color(v):
    c.setFillColor(HexColor(v))


def txt(x, y, s, size=10, bold=False, ink="#183337"):
    color(ink)
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.drawString(x, y, s)


def wrap(x, y, s, width=514, size=10, line=14):
    for t in simpleSplit(s, "Helvetica", size, width):
        txt(x, y, t, size)
        y -= line
    return y


def heading(y, num, s):
    txt(43, y, num, 12, True, "#147d70")
    txt(77, y, s, 16, True)
    return y - 24


txt(42, 748, "REPAIRDESK  /  PLATFORM DESIGN", 10, True, "#147d70")
txt(42, 710, "From phone response to dispatch", 25, True)
wrap(
    43,
    686,
    "Proposed integration contract. This prototype runs synthetic text events, not live calls.",
)
y = heading(639, "01", "Accept a verified call event")
wrap(
    43,
    y,
    "POST /v1/confirmation-batches loads the next service day from the booking platform. Check opt-in, DNC, timezone and technician slots before calling. A provider webhook POST /v1/call-events verifies signature, timestamp and replay ID, queues a bounded payload and returns 202.",
)
y = heading(531, "02", "Keep one source of schedule truth")
wrap(
    43,
    y,
    "Calling, Detail and Decision nodes share typed state. Language extraction cannot write the schedule. The Decision node locks the service run, checks the requested technician slot, updates the visit and refills an eligible preconfirmed waiter in one PostgreSQL transaction.",
)
wrap(
    43,
    451,
    "PostgreSQL tables: rd_customers, rd_visits, rd_technicians, rd_schedule, rd_waitlist, rd_call_responses, rd_runs and rd_audit_outbox. Unique (run, technician, slot) and (run, visit) protect the grid. Replays return the recorded decision; conflicting payloads are rejected.",
)
y = heading(361, "03", "Publish decisions and support human review")
wrap(
    43,
    y,
    "An outbox worker upserts transcripts, extracted JSON, knowledge citations and decisions into MongoDB repairdesk_v2.calls by run/event ID. After commit, publish booking.confirmed, .cancelled or .rescheduled. GET /v1/dispatch returns confirmed rows only, not reservations on hold.",
)
wrap(
    43,
    273,
    "Human staff read a restricted review queue and resolve issues via POST /v1/handoffs/{id}/resolve. Record operator, resolution reason and changes. A handoff is not proof staff already called.",
)
y = heading(202, "04", "Fail safely")
wrap(
    43,
    y,
    "Wrong key or no answer: record it, do not dispatch. Model error, unknown price or unsafe report: hold and route to staff. PostgreSQL conflicts: bounded retry. Mongo failure: retain the pending outbox; replay safely. Monitor queue age, dead letters and delivery errors. Restrict transcript access and retention.",
)
txt(
    43,
    49,
    "DESIGN ONLY  /  No live provider, webhook receiver or customer messaging is deployed.",
    9,
    False,
    "#446164",
)
txt(546, 49, "1 / 1", 9)
c.showPage()
c.save()
