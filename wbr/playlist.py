"""Encontra o vídeo de cada música no YouTube e cria a playlist semanal.

Quotas da API (grátis): 100 pesquisas por dia e 10 000 pontos por dia para o resto.
Criar a playlist custa cerca de 5 050 pontos, por isso cabe numa só execução por dia.
Os vídeos já encontrados ficam guardados em data/video_ids.json e não voltam a ser pesquisados.
"""

import json
import math
import re
import time
import unicodedata
from datetime import date, datetime, timedelta

from . import config
from .charts import _norm
from .youtube import build_description, build_title

CACHE_FILE = config.DATA / "video_ids.json"
LOG_FILE = config.DATA / "playlists.json"
MISS_RETRY_DAYS = 7

# Palavras que indicam versões que não queremos (a não ser que façam parte do título da música).
HARD_BAD = ["cover", "karaoke", "sped up", "slowed", "nightcore", "reaction", "tutorial",
            "instrumental", "8d", "remix", "reverb"]
SOFT_BAD = ["live", "mix", "lyrics", "letra"]


def _plain(text: str) -> str:
    """Minúsculas sem acentos nem pontuação, mas MANTÉM o texto entre parênteses (onde vem '(Cover)')."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


# ---------------------------------------------------------------- cache

def load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    config.DATA.mkdir(exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


# ---------------------------------------------------------------- escolha do vídeo

def _seconds(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def _tokens(text: str) -> set[str]:
    return {t for t in _norm(text).split() if len(t) > 1}


def score_candidate(song: dict, index: int, snippet: dict, details: dict) -> float:
    """Pontua um vídeo candidato; quanto mais alto, melhor correspondência com a música."""
    video_title = snippet.get("title", "")
    channel = snippet.get("channelTitle", "")
    v_norm, c_norm = _norm(video_title), _norm(channel)
    want_title, want_artist = _norm(song["title"]), _norm(song["artist"])

    score = -0.5 * index                       # a ordem de relevância da pesquisa conta um pouco
    if want_title and want_title in v_norm:
        score += 3
    else:
        score -= 3
    if channel.endswith("- Topic") or "vevo" in c_norm.split():
        score += 3
    artist_tokens = _tokens(song["artist"])
    if artist_tokens and artist_tokens & _tokens(channel):
        score += 2
    if want_artist and any(tok in v_norm for tok in artist_tokens):
        score += 1
    v_plain, want_plain = _plain(video_title), _plain(song["title"])
    for words, penalty in ((HARD_BAD, 4), (SOFT_BAD, 2)):
        for word in words:
            pattern = rf"\b{re.escape(word)}\b"
            if re.search(pattern, v_plain) and not re.search(pattern, want_plain):
                score -= penalty
    seconds = _seconds(details.get("contentDetails", {}).get("duration", ""))
    if seconds < 60 or seconds > 600:
        score -= 4
    views = int(details.get("statistics", {}).get("viewCount", 0) or 0)
    score += math.log10(views + 1) / 3        # até cerca de +3 para mil milhões de visualizações
    return score


def search_query(song: dict) -> str:
    """Texto de pesquisa: artista principal + título sem notas entre parênteses/retos."""
    title = re.sub(r"\s*[\(\[].*?[\)\]]", "", song["title"])
    title = re.sub(r"\s-\s.*$", "", title).strip() or song["title"]
    artist = re.split(r",|&|\bfeat\.?|\bft\.?|\bwith\b|\bx\b", song["artist"], flags=re.I)[0].strip()
    return f"{artist or song['artist']} {title}"


def find_video(yt, song: dict) -> dict | None:
    """Pesquisa a música (1 pesquisa) e devolve o melhor vídeo, ou None."""
    query = search_query(song)
    found = _call(lambda: yt.search().list(
        part="snippet", q=query, type="video", videoCategoryId="10", maxResults=5
    ).execute())
    items = found.get("items", [])
    ids = [it["id"]["videoId"] for it in items if it.get("id", {}).get("videoId")]
    if not ids:
        return None
    details = _call(lambda: yt.videos().list(
        part="contentDetails,status,statistics", id=",".join(ids)
    ).execute())
    by_id = {v["id"]: v for v in details.get("items", [])}

    best, best_score = None, -1e9
    for index, item in enumerate(items):
        vid = item["id"].get("videoId")
        info = by_id.get(vid)
        if not info:
            continue
        status = info.get("status", {})
        if status.get("privacyStatus") != "public" or not status.get("embeddable", True):
            continue
        score = score_candidate(song, index, item["snippet"], info)
        if score > best_score:
            best, best_score = {
                "id": vid,
                "title": item["snippet"].get("title", ""),
                "channel": item["snippet"].get("channelTitle", ""),
                "score": round(score, 1),
            }, score
    return best


def resolve_videos(yt, ranking: list[dict], cache: dict, budget: int = config.SEARCH_BUDGET) -> dict:
    """Garante um vídeo para cada música, pesquisando só as que ainda não estão em cache."""
    today = date.today()
    searches = 0
    for song in sorted(ranking, key=lambda s: s["rank"]):
        entry = cache.get(song["key"])
        if entry and entry.get("id"):
            continue
        if entry and entry.get("miss"):      # não encontrado antes: só repete passada uma semana
            if today - date.fromisoformat(entry["miss"]) < timedelta(days=MISS_RETRY_DAYS):
                continue
        if searches >= budget:
            print(f"  limite de {budget} pesquisas atingido; as restantes ficam para a próxima vez", flush=True)
            break
        searches += 1
        try:
            video = find_video(yt, song)
        except Exception as exc:  # noqa: BLE001
            if "quota" in str(exc).lower():
                print("  quota da Google esgotada; paro as pesquisas", flush=True)
                break
            print(f"  #{song['rank']} {song['title']}: erro na pesquisa ({exc})", flush=True)
            continue
        if video:
            video["checked"] = today.isoformat()
            cache[song["key"]] = video
            print(f"  #{song['rank']} {song['artist']} – {song['title']} → {video['id']} ({video['channel']}, {video['score']})", flush=True)
        else:
            cache[song["key"]] = {"miss": today.isoformat()}
            print(f"  #{song['rank']} {song['artist']} – {song['title']} → sem resultado", flush=True)
    print(f"Pesquisas feitas: {searches}", flush=True)
    return cache


# ---------------------------------------------------------------- playlist

def _status(exc: Exception):
    return getattr(getattr(exc, "resp", None), "status", None)


def _call(fn, retries: int = 4):
    """Repete em erros temporários da API (409, 5xx)."""
    for attempt in range(retries):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            if _status(exc) in (409, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(3 * (attempt + 1))
                continue
            raise


def publish_playlist(yt, ranking: list[dict], cache: dict, n_countries: int, pause: float = 0.8) -> dict:
    """Cria a playlist e acrescenta as músicas por ordem (1.º lugar primeiro)."""
    body = {
        "snippet": {
            "title": build_title(),
            "description": build_description(ranking, n_countries),
            "defaultLanguage": "pt",
        },
        "status": {"privacyStatus": config.PLAYLIST_PRIVACY},
    }
    playlist = _call(lambda: yt.playlists().insert(part="snippet,status", body=body).execute())
    playlist_id = playlist["id"]
    print(f"Playlist criada: https://www.youtube.com/playlist?list={playlist_id}", flush=True)

    added, missing, failed, used = 0, [], [], set()
    for song in sorted(ranking, key=lambda s: s["rank"]):
        entry = cache.get(song["key"]) or {}
        vid = entry.get("id")
        if not vid:
            missing.append(song["rank"])
            continue
        if vid in used:                       # duas músicas a apontar para o mesmo vídeo
            continue
        item = {"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}}
        try:
            _call(lambda: yt.playlistItems().insert(part="snippet", body=item).execute())
        except Exception as exc:  # noqa: BLE001
            if "quota" in str(exc).lower():
                print("Quota esgotada a meio da playlist; o resto fica por acrescentar.", flush=True)
                failed.append(song["rank"])
                break
            if _status(exc) in (400, 403, 404):   # vídeo indisponível: esquece-o para pesquisar outro
                cache.pop(song["key"], None)
                failed.append(song["rank"])
                print(f"  #{song['rank']}: vídeo indisponível ({exc.__class__.__name__}); será pesquisado de novo", flush=True)
                continue
            raise
        used.add(vid)
        added += 1
        time.sleep(pause)
    print(f"Músicas acrescentadas: {added}/100. Sem vídeo: {missing}. Falharam: {failed}", flush=True)
    return {"playlist_id": playlist_id, "added": added, "missing": missing, "failed": failed}


def log_playlist(result: dict) -> None:
    year, week, _ = date.today().isocalendar()
    log = json.loads(LOG_FILE.read_text(encoding="utf-8")) if LOG_FILE.exists() else []
    log.append({
        "year": year, "week": week, "created": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "url": f"https://www.youtube.com/playlist?list={result['playlist_id']}", "added": result["added"],
    })
    config.DATA.mkdir(exist_ok=True)
    LOG_FILE.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
