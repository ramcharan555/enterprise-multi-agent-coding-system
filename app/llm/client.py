from abc import ABC, abstractmethod
import re
from pydantic import BaseModel, Field


class LLMClient(ABC):

    @abstractmethod
    def generate(self, system_prompt, user_prompt):
        raise NotImplementedError


class SourcedAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=4800)
    citation_ids: list[str] = Field(min_length=1, max_length=12)


class GemmaAnswerClient(LLMClient):
    def generate(self, system_prompt, user_prompt):
        from app.llm.cloudflare import CloudflareChat, CloudflareError, StructuredOutputError
        from app.llm.config import DEFAULT_CLOUDFLARE_MODEL, configured_model, load_local_environment

        load_local_environment()
        if configured_model() != f"cloudflare:{DEFAULT_CLOUDFLARE_MODEL}":
            raise CloudflareError("Live repository answers require the configured Gemma 4 provider.")
        client = CloudflareChat.from_environment(DEFAULT_CLOUDFLARE_MODEL)
        reply = client.with_structured_output(SourcedAnswer).invoke(
            system_prompt + "\n" + user_prompt + "\nList the actually used evidence IDs in citation_ids, without brackets."
        )
        known = set(re.findall(r"^EVIDENCE ID: \[(E\d+)\]$", user_prompt, flags=re.M))
        if not set(reply.citation_ids) <= known or not reply.answer.strip():
            raise StructuredOutputError("Live answer did not return known evidence IDs.")
        return reply.answer.rstrip() + "\n\nEvidence " + " ".join(f"[{key}]" for key in dict.fromkeys(reply.citation_ids))


class MockLLMClient(LLMClient):

    def generate(self, system_prompt, user_prompt):
        evidence_ids = re.findall(
            r"EVIDENCE ID:\s*\[(E\d+)\]",
            user_prompt,
        )

        citations = " ".join(
            f"[{evidence_id}]"
            for evidence_id in evidence_ids[:3]
        )

        return (
            "Mock LLM response. "
            "The retrieval and context pipeline is working. "
            f"{citations}"
        )
