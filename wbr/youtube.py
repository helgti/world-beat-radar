"""Ligação à API do YouTube (grátis) e texto da playlist."""

import os
from datetime import date

from . import config

SCOPE = "https://www.googleapis.com/auth/youtube"
MAX_DESC = 4900


def get_client():
    """Cria o cliente do YouTube a partir das 3 chaves secretas (variáveis de ambiente)."""
    # Importações aqui dentro para o resto do projeto funcionar sem estas bibliotecas.
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=[SCOPE],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def build_title() -> str:
    year, week, _ = date.today().isocalendar()
    return f"Top 100 Europa – Semana {week} ({year}) | {config.CHANNEL_NAME}"


def build_description(ranking: list[dict], n_countries: int) -> str:
    new_entries = sum(1 for s in ranking if s.get("move") is None)
    has_history = any(s.get("move") != "na" for s in ranking)
    head = (
        "As 100 músicas mais ouvidas na Europa esta semana, do 1.º ao 100.º lugar.\n"
        f"Ranking calculado pelo {config.CHANNEL_NAME} a partir dos tops da Apple Music de {n_countries} países europeus.\n"
    )
    if has_history:
        head += f"Novas entradas desta semana: {new_entries}.\n"
    head += "\nRANKING\n"
    tail = "\n\nNova playlist todas as semanas. Subscreve o canal!"
    lines, used = [], len(head) + len(tail)
    for song in sorted(ranking, key=lambda s: s["rank"]):
        line = f"{song['rank']}. {song['artist']} – {song['title']}"
        if used + len(line) + 1 > MAX_DESC:
            lines.append("…")
            break
        lines.append(line)
        used += len(line) + 1
    return head + "\n".join(lines) + tail
