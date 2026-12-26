 
from dotenv import load_dotenv
import os

load_dotenv()


# NEPSE Specifics
DAILY_CIRCUIT = 1.15


# Settings
MAX_CAPTCHA_ATTEMPTS = 5
ENVIRONMENT = os.getenv("ENVIRONMENT", "live")

# Required

NAME = os.getenv("NAME")
ID = os.getenv("ID")
PHONE_NUMBER = os.getenv("PHONE_NUMBER")
NOT_UNIQUE_CLIENT_CODE = os.getenv("NOT_UNIQUE_CLIENT_CODE")
CLIENT_CODE = os.getenv("CLIENT_CODE")
PASSWORD = os.getenv("PASSWORD")


# CapMonster
CAPTCHA_SOLVER_API_KEY = os.getenv("CAPTCHA_SOLVER_API_KEY")
CAPTCHA_SOLVER_URL: str = os.getenv("CAPTCHA_SOLVER_URL") or "https://api.capmonster.cloud"

# Static from HAR
CLIENT_ID = int(os.getenv("CLIENT_ID", "0"))
REQUEST_OWNER = os.getenv("REQUEST_OWNER")
MEMBER_CODE = os.getenv("MEMBER_CODE")

# URLs
BASE_URL = os.getenv("BASE_URL")
WS_URL = f"wss://tms{MEMBER_CODE}.nepsetms.com.np/tmsapi/exskt/websocket?memberCode={MEMBER_CODE}"
ORDER_API_URL = f"{BASE_URL}/tmsapi/orderApi/order/"


# Safety check
if not CLIENT_CODE or not PASSWORD:
    raise RuntimeError("Set CLIENT_CODE and PASSWORD in .env file!")
 
