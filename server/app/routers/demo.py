from fastapi import APIRouter

from ..config import get_settings
from ..demo import DEMO_PASSWORD, DEMO_STUDENT, DEMO_TEACHER

router = APIRouter(prefix="/api", tags=["demo"])


@router.get("/demo")
async def demo_info():
    """Tells the login page whether to show the one-click demo accounts."""
    if not get_settings().demo_mode:
        return {"enabled": False, "accounts": [], "google": bool(get_settings().google_client_id)}
    return {
        "enabled": True,
        "google": bool(get_settings().google_client_id),
        "accounts": [
            {"role": "teacher", "label": "Teacher (Dr. Ayesha Malik)", "email": DEMO_TEACHER, "password": DEMO_PASSWORD},
            {"role": "student", "label": "Student (Ali Raza)", "email": DEMO_STUDENT, "password": DEMO_PASSWORD},
        ],
    }
