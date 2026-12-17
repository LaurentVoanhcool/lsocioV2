from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "lfi.db"

AGNES_BASE = os.environ.get("LFI_AGNES_BASE", "https://apihub.agnes-ai.com/v1")
TEXT_MODEL = os.environ.get("LFI_TEXT_MODEL", "agnes-3.0-flash")
TEXT_MODEL_FALLBACK = os.environ.get("LFI_TEXT_MODEL_FALLBACK", "agnes-2.5-flash")
IMAGE_MODEL = os.environ.get("LFI_IMAGE_MODEL", "agnes-image-2.5-flash")
MEDIA_DIR = Path(os.environ.get("LFI_MEDIA", str(BASE_DIR / "media")))
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

RESEARCH_TIMEOUT = 25.0
REFUSAL_MARKERS = ["je ne peux pas", "impossible de produire", "impossible de générer",
                   "aucun texte", "en tant qu'ia", "en tant qu'assistant"]

RPM_WINDOW_SECONDS = 60.0
DEFAULT_RPM_PER_KEY = 10
MAX_PARALLEL_PER_KEY = 1
FAIL_QUARANTINE_SECONDS = 120.0
FAIL_STREAK_LIMIT = 3
REQUEST_TIMEOUT = 180.0
CALL_ROUNDS = 3
CALL_ROUND_DELAY = 10.0
LLM_RETRIES = 3
RETRY_DELAY = 8.0
IMAGE_ROUNDS = 2

QCM_QUESTIONS = 8
QCM_AUTO_FILL = True

SOURCES_TIMEOUT = 20.0
SOURCES_MAX_PER_KIND = 4
SOURCES_KINDS = ["duckduckgo", "arxiv", "pubmed", "wikipedia", "crossref"]
SOURCES_USER_AGENT = "LFI/2027 (centre de recherche local; contact: local)"

ANIMATION_SECONDS = 600
ANIMATION_SCENES_MIN = 12

VOIX_EDITORIALE = (
    "Ligne éditoriale LFI 2027 : humanité, pacifisme, internationalisme, "
    "pro-BRICS, anti-impérialisme, soutien à La France insoumise et à "
    "Jean-Luc Mélenchon pour 2027, défense de Julian Assange. Voix fusionnée "
    "de George Steiner, Marx, Louis-Ferdinand Céline (sans vulgarité ni "
    "populisme), Rimbaud, Einstein, Nietzsche, Goethe, Freud et Dostoïevski : "
    "profonde pensée, conscience collective, excellence de la langue française."
)
