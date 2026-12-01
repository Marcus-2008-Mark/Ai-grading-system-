import json
import logging
import time
import uuid
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from pyngrok import ngrok
from config import Config
from auth import issue_lecturer_token, lecturer_required
import validation
import marker
import whatapp
import spreadsheet_manipulator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("ledger.main")

Config.validate()

app = Flask(__name__, template_folder=".")
app.config.from_object(Config)
CORS(app)

STATE_DIR = Config.STATE_DIR
RUBRIC_FILE = STATE_DIR / "current_rubric.json"



public_url = None


def start_ngrok_tunnel():
    
    global public_url
    try:
        ngrok.set_auth_token(Config.NGROK_AUTH_TOKEN)
        tunnel = ngrok.connect(5000, domain=Config.NGROK_DOMAIN)
        public_url = tunnel.public_url
        logger.info("🚀 Ngrok tunnel active! Students can access the submission portal at: %s", public_url)
    except Exception as exc:
        logger.error("Failed to establish ngrok tunnel: %s", exc)



def build_assignment_id(rubric: dict) -> str:
    question_ids = [q.get("id", "?") for q in rubric.get("questions", [])]
    return "+".join(question_ids) if question_ids else "unknown"

@app.get("/api/health")
def health():
    return jsonify(status="ok")

@app.get("/")
def index():
    register_url = (
        f"https://docs.google.com/spreadsheets/d/{Config.SHEETS_SPREADSHEET_ID}/edit?usp=sharing"
        if Config.SHEETS_SPREADSHEET_ID
        else ""
    )
    return render_template("index.html", error_message=None, register_url=register_url)

@app.post("/api/lecturer/login")
def login():
    data = request.get_json(silent=True) or {}
    password = data.get("password", "")
    if not password or password != app.config["LECTURER_PASSWORD"]:
        return jsonify(status="error", message="Invalid password"), 401
    token = issue_lecturer_token()
    return jsonify(status="success", token=token)

@app.post("/api/lecturer/rubric")
@lecturer_required
def set_rubric():
    payload = request.get_json(silent=True)
    is_valid, missing_fields = validation.validate_rubric_payload(payload)
    if not is_valid:
        return jsonify(status="error", message="Rubric is missing required fields", missing_fields=missing_fields), 400
    payload["saved_at"] = time.time()
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with open(RUBRIC_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
    except OSError as exc:
        logger.error("Failed writing rubric file: %s", exc)
        return jsonify(status="error", message="Could not save rubric"), 500
    question_texts = "\n\n".join(
        f"{q['id']}: {q['question']}" for q in payload["questions"]
    )
    
    link_line = f"\n{public_url}" if public_url else ""
    
    whatsapp_message = f"New assessment posted for {payload['course']}:\n\n{question_texts}....{link_line}"
    whatsapp_sent = whatapp.send_whatsapp_message(whatsapp_message)
    logger.info("Rubric saved for %s with %d questions", payload["course"], len(payload["questions"]))
    return jsonify(
        status="success",
        message="Rubric saved",
        question_count=len(payload["questions"]),
        whatsapp_sent=whatsapp_sent,
    )

@app.get("/api/lecturer/rubric")
@lecturer_required
def get_rubric():
    if not RUBRIC_FILE.exists():
        return jsonify(status="error", message="No rubric set yet"), 404
    with open(RUBRIC_FILE, "r", encoding="utf-8") as f:
        return jsonify(status="success", data=json.load(f))


@app.get("/api/lecturer/justifications")
@lecturer_required
def get_justifications():
    records = []
    if not Config.UPLOAD_DIR.exists():
        return jsonify(status="success", data=records)

    for course_dir in sorted(Config.UPLOAD_DIR.iterdir(), key=lambda p: p.name.lower()):
        if not course_dir.is_dir():
            continue
        just_dir = course_dir / "justifications"
        if not just_dir.exists():
            continue

        for record_file in sorted(just_dir.glob("*.json"), key=lambda p: p.name.lower()):
            try:
                with open(record_file, "r", encoding="utf-8") as f:
                    payload = json.load(f)
            except (OSError, json.JSONDecodeError):
                continue

            if isinstance(payload, dict) and payload.get("questions") is not None:
                record = payload
            else:
                record = {
                    "course": course_dir.name,
                    "matric_no": record_file.stem.replace("_", "/"),
                    "student_name": record_file.stem.replace("_", " "),
                    "questions": [],
                    "total_score": None,
                    "max_score": None,
                    "submitted_at": record_file.stat().st_mtime * 1000,
                    "pdf_file": "",
                    "justifications": payload.get("justifications", "") if isinstance(payload, dict) else "",
                }

            record.setdefault("course", course_dir.name)
            record.setdefault("matric_no", record_file.stem.replace("_", "/"))
            record.setdefault("student_name", record["matric_no"])
            record.setdefault("submitted_at", record_file.stat().st_mtime * 1000)
            record.setdefault("pdf_file", "")
            record.setdefault("questions", [])
            record.setdefault("total_score", None)
            record.setdefault("max_score", None)
            records.append(record)

    records.sort(key=lambda r: r.get("submitted_at", 0), reverse=True)
    return jsonify(status="success", data=records)


# Tracks unique IP addresses in memory during the active server session
SESSION_IPS = ()


@app.post("/api/student/submit")
def submit():
    
    global SESSION_IPS

    
    forwarded_header = request.headers.get("X-Forwarded-For")
    
    if forwarded_header:
        
        ip_address = forwarded_header.split(",")[0].strip()
        
    else:
        
        ip_address = request.remote_addr

    if ip_address in SESSION_IPS:
        return jsonify(status="error", message="This device has already submitted an assignment."), 400

    
    SESSION_IPS += (ip_address,)

    
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with open(STATE_DIR / "all_time_ips.txt", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {ip_address}\n")
    except OSError as exc:
        logger.error("Failed writing to historical IP log: %s", exc)
        
        
        

    file = request.files.get("file")
    matric_no = request.form.get("matric_no", "").strip()
    course = request.form.get("course", "").strip()
    filename = file.filename if file else ""

    is_valid, error_message = validation.validate_submission_request(matric_no, course, filename)
    if not is_valid:
        return jsonify(status="error", message=error_message), 400

    course_dir = Config.UPLOAD_DIR / course
    course_dir.mkdir(parents=True, exist_ok=True)

    duplicate_check_path = course_dir / f"{matric_no.replace('/', '_')}.pdf"
    if duplicate_check_path.is_file():
        return jsonify(status="error", message="This assignment has already been submitted."), 400

    destination = course_dir / f"{matric_no.replace('/', '_')}_{uuid.uuid4().hex[:8]}.pdf"
    try:
        file.save(destination)
    except OSError as exc:
        logger.error("Failed saving submission for %s: %s", matric_no, exc)
        return jsonify(status="error", message="Could not save submission"), 500

    logger.info("Received submission from %s for %s -> %s", matric_no, course, destination)

    if not RUBRIC_FILE.exists():
        return jsonify(status="error", message="No rubric has been set for marking yet"), 409

    try:
        with open(RUBRIC_FILE, "r", encoding="utf-8") as f:
            rubric = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Failed loading rubric: %s", exc)
        return jsonify(status="error", message="Rubric could not be read"), 500

    logger.info("Pausing before calling the AI marker to avoid rate limits")
    #time.sleep(45)

    marking_result = marker.mark_pdf(str(destination), rubric, app.config["GEMINI_API_KEY"])
    if marking_result["status"] != "success":
        return jsonify(status="partial", message="Submission saved but marking failed", marking=marking_result)

    evaluation = marking_result["data"]["evaluation"]
    extracted_matric = marking_result["data"]["matric_number"] or matric_no
    student_name = marking_result["data"]["student_name"]
    assignment_id = build_assignment_id(rubric)

    justification_dir = course_dir / "justifications"
    justification_dir.mkdir(parents=True, exist_ok=True)

    normalized_questions = []
    for q in evaluation.get("questions", []):
        score_reason = q.get("justification") or q.get("feedback") or "No explicit reason was returned by the marker."
        key_points = q.get("key_points_found") or []
        normalized_questions.append({
            **q,
            "reason": score_reason,
            "justification": score_reason,
            "key_points_found": key_points if isinstance(key_points, list) else [str(key_points)],
        })

    overall_reason = " ".join(
        f"{q.get('id', 'Q')}: {q.get('justification') or q.get('reason') or 'No reason provided.'}"
        for q in normalized_questions
    ).strip()

    marking_record = {
        "course": course,
        "matric_no": extracted_matric,
        "student_name": student_name,
        "total_score": evaluation.get("total_score"),
        "max_score": evaluation.get("total_max_score") or evaluation.get("max_score"),
        "questions": normalized_questions,
        "overall_reason": overall_reason,
        "submitted_at": time.time() * 1000,
        "pdf_file": destination.name,
    }

    record_path = justification_dir / f"{extracted_matric.replace('/', '_')}.json"
    try:
        with open(record_path, "w", encoding="utf-8") as f_just:
            json.dump(marking_record, f_just, indent=2)
    except OSError as exc:
        logger.exception("AI marked %s but failed to save its justification record", extracted_matric)
        justification_saved = False
        justification_error = "Could not save the marked-script justification."
    else:
        justification_saved = True
        justification_error = None

    sheet_result = spreadsheet_manipulator.record_result(
        spreadsheet_id=Config.SHEETS_SPREADSHEET_ID,
        credentials_path=str(Config.SHEETS_CREDENTIALS_PATH),
        course=course,
        matric_no=extracted_matric,
        student_name=student_name,
        assignment_id=assignment_id,
        evaluation=evaluation,
    )

    overall_status = "success" if sheet_result["status"] == "success" else "partial"
    if overall_status == "success":
        overall_message = "Submission marked and recorded"
        if not justification_saved:
            overall_message += "; the lecturer justification record could not be saved"
    else:
        overall_message = f"Submission marked but not recorded: {sheet_result['message']}"

    return jsonify(
        status=overall_status,
        message=overall_message,
        matric_no=extracted_matric,
        student_name=student_name,
        course=course,
        total_score=evaluation.get("total_score"),
        max_score=evaluation.get("total_max_score", evaluation.get("max_score")),
        questions=normalized_questions,
        recording=sheet_result,
        justification_saved=justification_saved,
        justification_error=justification_error,
    )
if __name__ == "__main__":
    start_ngrok_tunnel()
    
    app.run(host="0.0.0.0", port=5000, debug=True,  use_reloader=False)
