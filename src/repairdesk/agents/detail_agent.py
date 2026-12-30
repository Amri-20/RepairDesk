"""Use the configured LangChain extractor, then independently enforce safety boundaries."""

import re

from ..domain import Call, Details, State
from ..knowledge import retrieve
from ..language import clean, exact_slot, signals


def detail_agent(chain):
    def run(state: State):
        call = Call.model_validate(state["call"])
        update = {"route": state["route"] + ["details"]}
        if not call.reply:
            return {**update, "disposition": "unclear"}
        try:
            facts = Details.model_validate(chain.invoke({"reply": call.reply}))
        except Exception:
            return {**update, "disposition": "extractor_error"}
        dnc, urgent, absent = signals(call.reply)
        update["detail"] = facts.model_dump()
        if dnc or facts.opt_out:
            return {**update, "disposition": "opt_out"}
        if urgent or facts.urgent:
            return {**update, "disposition": "urgent"}
        if absent or facts.availability == "absent":
            return {**update, "disposition": "absent"}
        # The original question, not a model paraphrase, determines what may be quoted.
        pieces = [piece.strip() for piece in re.split(r"[;\n।]", call.reply) if piece.strip()]
        raw_questions = [
            piece
            for piece in pieces
            if re.search(
                r"\?|\b(how much|how do|how can|what is|what are|is rescheduling)\b|कितन|कैसे|क्या|कौन",
                piece,
                re.I,
            )
        ]
        question = " and ".join(raw_questions) if raw_questions else None
        if not question and facts.question:
            question = facts.question if clean(facts.question) in clean(call.reply) else call.reply
        if question:
            update["detail"]["question"] = question
            evidence = retrieve(question)
            update["faq"] = evidence
            update["conversation"] = state["conversation"] + [
                {"speaker": "agent", "text": evidence["answer"], "source": evidence["source"]}
            ]
            if not evidence["matched"]:
                return {**update, "disposition": "unknown_answer"}
        verified = exact_slot(call.reply)
        raw = clean(call.reply)
        grounded = (
            facts.problem
            and facts.landmark
            and clean(facts.problem) in raw
            and clean(facts.landmark) in raw
            and clean(facts.problem) != clean(facts.landmark)
        )
        if (
            not grounded
            or not verified
            or facts.preferred_slot != verified
            or facts.availability != "available"
        ):
            return {**update, "disposition": "unclear"}
        return {**update, "disposition": "confirmed"}

    return run
