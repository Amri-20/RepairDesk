"""Record the keypad choice; never treat silence or an unexpected key as consent."""

from ..domain import Call, State
from ..language import signals

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = "What is the appliance problem, nearby landmark and exact preferred time (09:00, 11:00, 14:00 or 16:00 IST)? Hindi or English is fine."


def calling_agent(repo):
    def run(state: State):
        call = Call.model_validate(state["call"])
        cached, context = repo.prepare(call)
        if cached is not None:
            return {"result": cached, "route": ["replay"]}
        chat = [{"speaker": "agent", "text": MENU}]
        if call.key is not None:
            chat.append({"speaker": "customer", "text": call.key})
        opt_out, urgent, _ = signals(call.reply)
        if context["do_not_call"]:
            action = "suppressed"
            chat = []
        elif opt_out:
            action = "opt_out"
        elif urgent:
            action = "urgent"
        elif call.key is None:
            action = "no_answer"
        elif call.key == "2":
            action = "cancelled"
        elif call.key in {"1", "3"}:
            action = "collect"
            ack = "You chose confirmation." if call.key == "1" else "You chose rescheduling."
            chat.append({"speaker": "agent", "text": ack + " " + ASK})
        else:
            action = "invalid_key"
        if call.reply and action != "suppressed":
            chat.append({"speaker": "customer", "text": call.reply})
        return {
            "route": ["calling"],
            "conversation": chat,
            "disposition": action,
            "detail": None,
            "faq": None,
        }

    return run
