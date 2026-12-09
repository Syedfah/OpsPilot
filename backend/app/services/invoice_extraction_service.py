import logging

from groq import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
    APIStatusError
)
from langchain_core.exceptions import OutputParserException
from pydantic import ValidationError

from app.core.llm import get_llm
from app.core.ai_monitoring import invoke_monitored
from app.security.prompt_guard import inspect_untrusted_input
from app.prompts.invoice_prompt import invoice_extraction_prompt
from app.schemas.invoice_extraction import InvoiceExtraction


logger = logging.getLogger(__name__)

MAX_INVOICE_TEXT_LENGTH = 50000


class InvoiceExtractionError(Exception):
    pass


def extract_invoice_information(
    invoice_text: str
) -> InvoiceExtraction:

    invoice_text = invoice_text.strip()

    if not invoice_text:
        raise ValueError("Invoice text cannot be empty.")

    if len(invoice_text) > MAX_INVOICE_TEXT_LENGTH:
        raise ValueError("Invoice text exceeds the allowed length.")

    inspection = inspect_untrusted_input(
        invoice_text,
        max_length=MAX_INVOICE_TEXT_LENGTH,
    )

    if not inspection["allowed"]:

        logger.warning("Invoice input rejected by security guard.")

        raise InvoiceExtractionError(
            "Invoice requires manual security review."
        )

    try:
        structured_llm = get_llm().with_structured_output(
            InvoiceExtraction,
            method="function_calling"
        )

        extraction_chain = (
            invoice_extraction_prompt | structured_llm
        )

        result = invoke_monitored(
            extraction_chain,
            {"invoice_text": invoice_text},
            "invoice_extraction",
        )

        if not isinstance(result, InvoiceExtraction):
            raise InvoiceExtractionError(
                "Invalid invoice extraction response."
            )

        logger.info("Invoice information extracted successfully.")

        return result

    except AuthenticationError:
        logger.error("Groq authentication failed.")
        raise InvoiceExtractionError(
            "AI service authentication failed."
        ) from None

    except RateLimitError:
        logger.warning("Groq rate limit exceeded.")
        raise InvoiceExtractionError(
            "AI service rate limit exceeded. Try again later."
        ) from None

    except APITimeoutError:
        logger.warning("Groq request timed out.")
        raise InvoiceExtractionError(
            "AI extraction request timed out."
        ) from None

    except APIConnectionError:
        logger.error("Unable to connect to Groq.")
        raise InvoiceExtractionError(
            "Unable to connect to the AI service."
        ) from None

    except APIStatusError as error:
        logger.error(
            "Groq API request failed. Status: %s",
            error.status_code
        )
        raise InvoiceExtractionError(
            "AI service request failed."
        ) from None

    except (OutputParserException, ValidationError):
        logger.warning("Invalid structured invoice response.")
        raise InvoiceExtractionError(
            "AI returned invalid invoice information."
        ) from None