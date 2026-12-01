import re
from typing import Optional, Tuple, List

ALLOWED_EXTENSIONS = {"pdf"}
MATRIC_PATTERN = re.compile(r"^[A-Za-z0-9/_-]{3,50}$")
REQUIRED_RUBRIC_QUESTION_FIELDS = ("id", "question", "max_score", "key_points")


def is_allowed_filename(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_submission_request(matric_no: str, course: str, filename: str) -> Tuple[bool, Optional[str]]:
    if not matric_no or not matric_no.strip():
        return False, "matric_no is required"

    if not MATRIC_PATTERN.match(matric_no.strip()):
        return False, "matric_no contains invalid characters"

    if not course or not course.strip():
        return False, "course is required"

    if not filename:
        return False, "No file was submitted"

    if not is_allowed_filename(filename):
        return False, "File must be a .pdf"

    return True, None


def validate_rubric_payload(payload: dict) -> Tuple[bool, List[str]]:
    missing = []

    if not isinstance(payload, dict):
        return False, ["request body must be a JSON object"]

    if not payload.get("course"):
        missing.append("course")

    questions = payload.get("questions")
    if not questions or not isinstance(questions, list):
        missing.append("questions (must be a non-empty list)")
        return False, missing

    for i, question in enumerate(questions):
        for field in REQUIRED_RUBRIC_QUESTION_FIELDS:
            if field not in question or question[field] in (None, "", []):
                missing.append(f"questions[{i}].{field}")

    return len(missing) == 0, missing