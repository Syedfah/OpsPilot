import json

from app.core.llm import get_llm
from app.core.ai_monitoring import invoke_monitored
from app.security.prompt_guard import inspect_untrusted_input
from app.rag.retrieval import retrieve_policy_context
from app.prompts.policy_prompt import POLICY_ANSWER_PROMPT
from app.schemas.rag import (
    PolicyAnswerOutput,
    PolicyAnswerResponse,
    PolicySource,
)


class PolicyAnswerError(Exception):
    pass


def insufficient_evidence(question: str) -> PolicyAnswerResponse:

    return PolicyAnswerResponse(
        question=question,
        answer="Insufficient policy evidence to answer this question.",
        status="insufficient_evidence",
        sources=[],
    )


def answer_policy_question(
    question: str,
    top_k: int = 5,
    document_id: int | None = None,
) -> PolicyAnswerResponse:

    inspection = inspect_untrusted_input(question)

    if not inspection["allowed"]:

        return insufficient_evidence(question)

    sources = retrieve_policy_context(
        question=question,
        top_k=top_k,
        document_id=document_id,
    )

    if not sources:
        return insufficient_evidence(question)

    for source in sources:

        inspection = inspect_untrusted_input(
            source["content"]
        )

        if not inspection["allowed"]:

            return insufficient_evidence(question)

    evidence = [
        {
            "source_id": source["source_id"],
            "filename": source["filename"],
            "page_number": source["page_number"],
            "content": source["content"],
        }
        for source in sources
    ]

    context = json.dumps(
        evidence,
        ensure_ascii=False,
    )

    try:

        structured_llm = get_llm().with_structured_output(
            PolicyAnswerOutput,
            method="function_calling",
        )

        chain = POLICY_ANSWER_PROMPT | structured_llm

        result = invoke_monitored(
            chain,
            {
                "question": question,
                "context": context,
            },
            "policy_answer",
        )

    except Exception:
        raise PolicyAnswerError(
            "Unable to generate a policy answer."
        ) from None

    if not isinstance(result, PolicyAnswerOutput):
        raise PolicyAnswerError(
            "Invalid policy answer response."
        )

    if result.status == "insufficient_evidence":
        return insufficient_evidence(question)

    if not result.answer.strip():
        return insufficient_evidence(question)

    source_map = {
        source["source_id"]: source
        for source in sources
    }

    cited_ids = list(dict.fromkeys(result.source_ids))

    if not cited_ids:
        return insufficient_evidence(question)

    if any(
        source_id not in source_map
        for source_id in cited_ids
    ):
        return insufficient_evidence(question)

    verified_sources = [
        PolicySource(**source_map[source_id])
        for source_id in cited_ids
    ]

    return PolicyAnswerResponse(
        question=question,
        answer=result.answer,
        status="answered",
        sources=verified_sources,
    )
