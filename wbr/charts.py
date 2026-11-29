"""Recolha dos tops por país (Apple Music) e agregação num Top 100 Europa."""

import json
import re
import time
import unicodedata
import urllib.request
from collections import defaultdict
from datetime import date

from . import config

FEED = "https://rss.applemarketingtools.com/api/v2/{cc}/music/most-played/100/songs.json"


def _get(url: str, retries: int = 2) -> bytes:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "WorldBeatRadar/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 * (attempt + 1))
    raise last  # type: ignore[misc]


def _norm(text: str) -> str:
    """Normaliza título/artista para juntar a mesma música em países diferentes."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\(.*?\)|\[.*?\]", " ", text)   # remove (feat. X), (Remix), etc.
    text = re.sub(r"\s-\s.*$", "", text)             # remove " - Single", " - From ..."
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def fetch_country(cc: str) -> list[dict]:
    data = json.loads(_get(FEED.format(cc=cc)))
    return data["feed"]["results"]


def aggregate(per_country: dict[str, list[dict]]) -> list[dict]:
    """Soma pontos (101 - posição, vezes o peso do país) e devolve as 100 melhores."""
    songs: dict[str, dict] = {}
    score: dict[str, float] = defaultdict(float)
    countries: dict[str, int] = defaultdict(int)

    for cc, results in per_country.items():
        weight = config.WEIGHTS.get(cc, 1.0)
        seen_in_country = set()
        for pos, item in enumerate(results[:100], start=1):
            key = f"{_norm(item['name'])}|{_norm(item['artistName'])}"
            if key in seen_in_country:      # versões repetidas no mesmo país contam uma vez
                continue
            seen_in_country.add(key)
            score[key] += weight * (101 - pos)
            countries[key] += 1
            if key not in songs:
                songs[key] = {
                    "key": key,
                    "title": item["name"],
                    "artist": item["artistName"],
                    "art": item.get("artworkUrl100", ""),
                    "url": item.get("url", ""),
                }

    ordered = sorted(songs, key=lambda k: (-score[k], -countries[k], songs[k]["title"]))[:100]
    ranking = []
    for rank, key in enumerate(ordered, start=1):
        song = dict(songs[key])
        song.update(rank=rank, score=round(score[key], 1), countries=countries[key])
        ranking.append(song)
    return ranking


def add_movement(ranking: list[dict], previous: dict[str, int]) -> None:
    """Acrescenta 'move': inteiro (+sobe, -desce, 0 igual), None se for novo,
    ou "na" em todas se ainda não há semana anterior (primeira execução)."""
    if not previous:
        for song in ranking:
            song["prev_rank"] = None
            song["move"] = "na"
        return
    for song in ranking:
        prev = previous.get(song["key"])
        song["prev_rank"] = prev
        song["move"] = None if prev is None else prev - song["rank"]


def load_previous() -> dict[str, int]:
    path = config.DATA / "last.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {s["key"]: s["rank"] for s in data["ranking"]}


def save_ranking(ranking: list[dict], n_countries: int) -> None:
    config.DATA.mkdir(exist_ok=True)
    year, week, _ = date.today().isocalendar()
    payload = {
        "year": year,
        "week": week,
        "countries": n_countries,
        "ranking": [
            {k: s[k] for k in ("key", "rank", "title", "artist", "score", "countries")} for s in ranking
        ],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    (config.DATA / "last.json").write_text(text, encoding="utf-8")
    (config.DATA / f"ranking_{year}-W{week:02d}.json").write_text(text, encoding="utf-8")


def build_ranking() -> tuple[list[dict], int]:
    """Vai buscar os tops, agrega e devolve (ranking, nº de países que responderam).

    Os países que falham (erros temporários da Apple) são repetidos até 3 rondas.
    """
    per_country: dict[str, list[dict]] = {}
    pending = list(config.COUNTRIES)
    for round_no in range(1, 4):
        failed = []
        for cc in pending:
            try:
                per_country[cc] = fetch_country(cc)
                print(f"  {cc}: {len(per_country[cc])} músicas", flush=True)
            except Exception as exc:  # noqa: BLE001
                failed.append(cc)
                print(f"  {cc}: falhou ({exc})", flush=True)
        pending = failed
        if not pending:
            break
        if round_no < 3:
            print(f"Ronda {round_no}: a repetir {len(pending)} países ({', '.join(pending)})…", flush=True)
            time.sleep(20)
    if pending:
        print(f"Aviso: sem dados de {', '.join(pending)}", flush=True)
    if len(per_country) < config.MIN_COUNTRIES:
        raise RuntimeError(
            f"Só {len(per_country)} países responderam (mínimo {config.MIN_COUNTRIES}). Não vou publicar."
        )
    ranking = aggregate(per_country)
    add_movement(ranking, load_previous())
    return ranking, len(per_country)
