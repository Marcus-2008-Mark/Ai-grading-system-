import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional
import gspread
from google.oauth2.service_account import Credentials
from gspread.exceptions import WorksheetNotFound

logger = logging.getLogger("ledger.spreadsheet")
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
HEADER_ROW = ["Matric No", "Name", "Assignment ID", "Total Score", "Max Score", "Percentage", "Breakdown", "Last Updated"]
MAX_WORKSHEET_TITLE_LENGTH = 100

def _build_client(credentials_path: str) -> gspread.Client:
    credentials = Credentials.from_service_account_file(credentials_path, scopes=SCOPES)
    return gspread.authorize(credentials)

def _sanitize_worksheet_title(course: str) -> str:
    title = course.strip()[:MAX_WORKSHEET_TITLE_LENGTH]
    return title or "Untitled Course"

def _get_or_create_worksheet(client: gspread.Client, spreadsheet_id: str, course: str) -> gspread.Worksheet:
    spreadsheet = client.open_by_key(spreadsheet_id)
    title = _sanitize_worksheet_title(course)
    try:
        worksheet = spreadsheet.worksheet(title)
    except WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(title=title, rows=1000, cols=len(HEADER_ROW))
        worksheet.append_row(HEADER_ROW)
        logger.info("Created new worksheet '%s'", title)
    return worksheet

def _find_existing_row(worksheet: gspread.Worksheet, matric_no: str, assignment_id: str) -> Optional[int]:
    records = worksheet.get_all_values()
    for row_index, row in enumerate(records[1:], start=2):
        if len(row) >= 3 and row[0] == matric_no and row[2] == assignment_id:
            return row_index
    return None

def record_result(
    spreadsheet_id: str,
    credentials_path: str,
    course: str,
    matric_no: str,
    student_name: str,
    assignment_id: str,
    evaluation: Dict[str, Any],
) -> Dict[str, Any]:
    if not spreadsheet_id or not credentials_path:
        return {"status": "error", "message": "Spreadsheet ID or credentials path not configured"}
    
    if not Path(credentials_path).exists():
        return {"status": "error", "message": f"Credentials file not found at {credentials_path}"}
    
    total_score = evaluation.get("total_score", 0)
    total_max_score = evaluation.get("total_max_score", 0)
    percentage = round((total_score / total_max_score) * 100, 1) if total_max_score else 0
    
    breakdown = ", ".join(
        f"{q.get('id')}:{q.get('score')}/{q.get('max_score')}" 
        for q in evaluation.get("questions", [])
    )
    timestamp = datetime.now(timezone.utc).isoformat()
    
    row_values = [
        matric_no,
        student_name or "",
        assignment_id,
        total_score,
        total_max_score,
        percentage,
        breakdown,
        timestamp,
    ]
    
    try:
        client = _build_client(credentials_path)
        worksheet = _get_or_create_worksheet(client, spreadsheet_id, course)
        existing_row = _find_existing_row(worksheet, matric_no, assignment_id)
        
        if existing_row is not None:
            worksheet.update(values=[row_values], range_name=f"A{existing_row}:H{existing_row}")
            logger.info("Updated existing row for %s on %s", matric_no, assignment_id)
            action = "updated"
        else:
            worksheet.append_row(row_values)
            logger.info("Created new row for %s on %s", matric_no, assignment_id)
            action = "created"
            
    except Exception as exc:
        logger.error("Failed recording %s to sheet: %s", matric_no, exc)
        return {"status": "error", "message": f"Failed writing to spreadsheet: {exc}"}
        
    return {"status": "success", "message": f"Row {action} in spreadsheet", "action": action}

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    TEST_SPREADSHEET_ID = "1GFehWm1W7zmFywfUOOXpRbA7O3uNzcB9eyh3VUJTPSM"

    # Fixed the incorrect character suffix 'd' in the default fallback string parameter matching criteria
    TEST_CREDENTIALS_PATH = "profound-hearth-494423-a2-a35c2469fb2d.json"
    
    TEST_COURSE = "Philosophy of Engineering"
    TEST_MATRIC = "ENG/2026/089"
    TEST_STUDENT_NAME = "John Doe"
    TEST_ASSIGNMENT_ID = "q1+q2"

    MOCK_AI_EVALUATION = {
        "total_score": 8,
        "total_max_score": 10,
        "questions": [
            {"id": "q1", "score": 4, "max_score": 5},
            {"id": "q2", "score": 4, "max_score": 5}
        ]
    }

    print("--- STARTING SPREADSHEET WRITING TEST ---")
    
    result = record_result(
        spreadsheet_id=TEST_SPREADSHEET_ID,
        credentials_path=TEST_CREDENTIALS_PATH,
        course=TEST_COURSE,
        matric_no=TEST_MATRIC,
        student_name=TEST_STUDENT_NAME,
        assignment_id=TEST_ASSIGNMENT_ID,
        evaluation=MOCK_AI_EVALUATION
    )

    print("\n--- EXECUTION RESULT OUTCOME ---")
    import json
    print(json.dumps(result, indent=2))
