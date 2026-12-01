import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get("LEDGER_SECRET_KEY", "")
    LECTURER_PASSWORD = os.environ.get("LEDGER_LECTURER_PASSWORD", "")
    
    # Secure environment variable extraction mapping to prevent unauthorized key exposures
    GEMINI_API_KEY =os.environ.get("API_KEY",os.getenv('API_KEY'))
    
    NGROK_DOMAIN = os.environ.get("NGROK_DOMAIN", "")
    NGROK_AUTH_TOKEN = os.environ.get("NGROK_AUTH_TOKEN", "")
    
    SHEETS_SPREADSHEET_ID = os.environ.get("LEDGER_SHEETS_SPREADSHEET_ID", "")
    
    # Corrected the default root file matching string to eliminate structural directory path drift
    SHEETS_CREDENTIALS_PATH = Path(os.environ.get("LEDGER_SHEETS_CREDENTIALS_PATH", "profound-hearth-494423-a2-a35c2469fb2.json"))
    
    UPLOAD_DIR = Path(os.environ.get("LEDGER_UPLOAD_DIR", "submissions"))
    STATE_DIR = Path(os.environ.get("LEDGER_STATE_DIR", "state"))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOWED_EXTENSIONS = {"pdf"}

    @classmethod
    def validate(cls) -> None:
        required_keys = (
            "SECRET_KEY",
            "LECTURER_PASSWORD",
            "GEMINI_API_KEY",
            "SHEETS_SPREADSHEET_ID",
            "NGROK_DOMAIN",
            "NGROK_AUTH_TOKEN"
        )
        missing = [
            name for name in required_keys if not getattr(cls, name)
        ]
        if missing:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
            
        cls.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        cls.STATE_DIR.mkdir(parents=True, exist_ok=True)
