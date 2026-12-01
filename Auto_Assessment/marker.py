import json
import re
import os
import logging
from typing import Dict, Any, Optional
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("ledger.marker")
MODEL_NAME = "openai/gpt-oss-20b"
MAX_ATTEMPTS = 3
GROQ_KEY = os.getenv("API_KEY")

MATRIC_PATTERN = re.compile(r"Matric\s*(?:No\.?|Number)\s*:?\s*([A-Za-z0-9/]+)", re.IGNORECASE)
NAME_PATTERN = re.compile(r"(?:Student\s*)?Name\s*:\s*(.+)", re.IGNORECASE)

def extract_text_from_pdf(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            pages.append(page.extract_text() or "")
        except PdfReadError as exc:
            raise ValueError(f"Failed extracting text from page {i} of {pdf_path}") from exc
    return "\n".join(pages).strip()

def extract_matric_number(text: str) -> Optional[str]:
    match = MATRIC_PATTERN.search(text)
    return match.group(1).upper() if match else None

def extract_student_name(text: str) -> Optional[str]:
    match = NAME_PATTERN.search(text)
    return match.group(1).strip().splitlines()[0] if match else None

def build_prompt(submission_text: str, rubric: dict) -> str:
    rubric_block = json.dumps(rubric, indent=2)
    return f"""You are an expert university professor marking a 500-level (final year) engineering management assignment against a strict rubric.  

RUBRIC (JSON, one entry per question): 
{rubric_block} 

STUDENT SUBMISSION (raw extracted text): 
\"\"\" 
{submission_text} 
\"\"\" 

HELP COMMAND EXCEPTION:
If the student text is exactly "/help", halt grading. Return JSON explaining the criteria, 2020+ citation limits, and structural expectations.

500-LEVEL ADVANCED EVALUATION PROTOCOLS:
1. STRICT REFERENCE FILTER (CRITICAL): The rubric demands more than 50 references, all dated 2020 or above. You must count the total number of references. If the total is 50 or fewer, or if there are citations older than 2020 (e.g., standard textbooks from 1995, 2008, 2015), you must aggressively penalize this key point. Use your live web search to randomly audit references to ensure they are real and match the year stated.
2. DETECTING AI "SURFACE-LEVEL" PLAGIARISM: 500-level papers require engineering depth. If the submission reads like a generic textbook summary—relying heavily on basic definitions (like listing Fayol's 14 principles or simple descriptions of Top/Middle/Lower management) without deep case analysis, mathematical metrics, quantitative training models, or industry-specific systems engineering—it shows low human thought. Deduct heavily under the "independent thought, critical analysis, and calculations/models" key points.
3. AI VOICE PENALTY: Flag and penalize synthetic AI writing styles. Look for standard LLM hallmarks: perfectly symmetrical transitions ("Furthermore," "In conclusion," "It is important to note"), highly generic recommendations that lack real-world geographical/local context, or failure to tie general management directly to complex technical engineering workloads.
4. ZERO PERFECT SCORES: Cap the absolute maximum possible score at 90-95% to account for the high probability of automated assistance. No individual question or final score may receive 100%.

Mark each question independently. Award partial credit strictly proportional to how deeply and authentically the key points are addressed under 500-level academic standards.


Return ONLY valid JSON in this exact shape: 
{{ 
  "questions": [ 
    {{ 
      "id": "<question id from rubric>", 
      "score": <number>, 
      "max_score": <number from rubric>, 
      "key_points_found": ["<key points that were present and factually verified>"], 
      "justification": "<one short sentence detailing the grading deduction or reference audit result>" 
    }} 
  ], 
  "total_score": <sum of question scores>, 
  "total_max_score": <sum of question max_scores> 
}}"""


def mark_pdf(pdf_path: str, rubric: dict, api_key: str) -> Dict[str, Any]:
    try:
        submission_text = extract_text_from_pdf(pdf_path)
    except (FileNotFoundError, PdfReadError, ValueError) as exc:
        return {"status": "error", "message": f"Could not read PDF: {exc}", "data": None}

    if not submission_text:
        return {"status": "error", "message": "PDF text extraction resulted in an empty string", "data": None}

    matric_number = extract_matric_number(submission_text)
    student_name = extract_student_name(submission_text)

    if matric_number is None:
        logger.warning("Could not find a matric number in %s", pdf_path)

    if not api_key:
        return {"status": "error", "message": "GROQ_API_KEY is not configured", "data": None}

    prompt = build_prompt(submission_text, rubric)
    client = OpenAI(api_key=api_key,
                    base_url="https://api.groq.com/openai/v1")
    evaluation = None
    last_error: Optional[Exception] = None
    attempts_made = 0

    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempts_made = attempt
        try:
            logger.info("Contacting Groq (attempt %d/%d)...", attempt, MAX_ATTEMPTS)
            response = client.responses.create(
                model=MODEL_NAME,
                input=f"You are an expert university professor marking a 500-level (final year) engineering management assignment against a strict rubric.\n\nTask: {prompt}",
                temperature=0.0
            )

        except (APIConnectionError, APITimeoutError, APIStatusError) as exc:
            last_error = exc
            is_retryable = not isinstance(exc, APIStatusError) or exc.status_code in (429, 500, 502, 503, 504)
            if not is_retryable or attempt == MAX_ATTEMPTS:
                break
            logger.warning("Transient API failure on attempt %d/%d: %s", attempt, MAX_ATTEMPTS, exc)
            continue

        response_text = response.output_text
        if not response_text:
            last_error = ValueError("Received an empty response from the Groq API")
            break

        response_text = response_text.strip()
        if response_text.startswith("```") and response_text.endswith("```"):
            response_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", response_text, flags=re.IGNORECASE)

        try:
            candidate = json.loads(response_text)
        except json.JSONDecodeError as exc:
            last_error = ValueError("Groq returned invalid JSON")
            last_error.__cause__ = exc
            break

        required_fields = ("questions", "total_score", "total_max_score")
        if not isinstance(candidate, dict) or not all(field in candidate for field in required_fields):
            last_error = ValueError("Groq response missing required fields")
            break

        evaluation = candidate
        break

    if evaluation is None:
        return {"status": "error", "message": f"AI marking failed after {attempts_made} API attempt(s): {last_error}", "data": None}

    return {
        "status": "success",
        "message": "Student submission evaluated successfully",
        "data": {
            "matric_number": matric_number,
            "student_name": student_name,
            "evaluation": evaluation,
        },
    }
