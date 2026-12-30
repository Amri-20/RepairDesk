"""All people, messages, slots and facts in these fixtures are synthetic."""

from .domain import SLOTS, Call

TECHS = (("T1", "Asha", "washer"), ("T2", "Kabir", "fridge"), ("T3", "Noor", "ac"))
VISITS = [(f"V{i + 1:02d}", f"C{i + 1:02d}", TECHS[i // 4][0], SLOTS[i % 4]) for i in range(10)]
# Priority, customer, skill, exact pre-consented appointment window.
WAIT = [
    (1, "C11", "washer", "16:00"),
    (2, "C12", "fridge", "09:00"),
    (3, "C13", "ac", "09:00"),
    (4, "C14", "washer", "11:00"),
]


def demo_cases() -> list[tuple[Call, str]]:
    entries = [
        ("V01", "7", "", "invalid_key"),
        ("V02", None, "", "no_answer"),
        ("V03", "1", "Actually, I will not be home", "absent"),
        ("V05", "3", "Come sometime after lunch, maybe", "unclear"),
        ("V07", "3", "Fridge leaks; near Lake Gate; 09:00", "slot_full"),
        ("V08", "1", "There is a burning smell from the fridge", "urgent"),
        ("V09", "1", "How much will the repair cost?", "unknown_answer"),
        ("V10", "1", "Do not call me again", "opt_out"),
        ("V04", "2", "", "cancelled"),
        ("V06", "1", "फ्रिज ठंडा नहीं हो रहा; मंदिर के पास; 11:00", "confirmed"),
    ]
    return [
        (Call(visit_id=v, event_id=f"demo-{i:02d}", key=k, reply=t), a)
        for i, (v, k, t, a) in enumerate(entries, 1)
    ]
