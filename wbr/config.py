"""Configuração do canal World Beat Radar. Tudo o que podes querer ajustar está aqui."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
OUT = ROOT / "out"

CHANNEL_NAME = "World Beat Radar"

# Países incluídos no Top 100 Europa (códigos das lojas Apple Music).
COUNTRIES = [
    "at", "be", "bg", "ch", "cy", "cz", "de", "dk", "ee", "es", "fi",
    "fr", "gb", "gr", "hr", "hu", "ie", "is", "it", "lt", "lu", "lv",
    "mt", "nl", "no", "pl", "pt", "ro", "se", "si", "sk",
]

# Peso de cada país na soma de pontos (1.0 = igual para todos).
# Exemplo para dar mais peso aos mercados grandes: WEIGHTS = {"de": 1.5, "fr": 1.5, "gb": 1.5}
WEIGHTS: dict[str, float] = {}

# Se menos países do que isto responderem, o vídeo NÃO é publicado.
MIN_COUNTRIES = 20

# Duração de cada slide, em segundos.
SECONDS_INTRO = 5.0
SECONDS_OUTRO = 7.0
SECONDS_PER_SONG = 3.5       # posições 100 a 11
SECONDS_PER_TOP10 = 7.0      # posições 10 a 2
SECONDS_NUMBER_ONE = 10.0    # posição 1

VIDEO_SIZE = (1920, 1080)
FPS = 25

PRIVACY = "public"           # "public", "unlisted" ou "private"

# --- Playlist do YouTube -------------------------------------------------
PLAYLIST_PRIVACY = "public"   # "public", "unlisted" ou "private"
SEARCH_BUDGET = 95            # máx. de pesquisas por execução (o limite da Google é 100 por dia)
MIN_RESOLVED = 80             # não publica a playlist se houver menos vídeos encontrados do que isto
