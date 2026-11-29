"""Descrição do vídeo e upload para o YouTube (API oficial, grátis)."""

import os
from datetime import date
from pathlib import Path

from . import config

MAX_DESC = 4900


def build_title() -> str:
    year, week, _ = date.today().isocalendar()
    return f"Top 100 Europa – Semana {week} ({year}) | {config.CHANNEL_NAME}"


def build_description(ranking: list[dict], chapters: list[tuple[str, str]], n_countries: int) -> str:
    head = (
        f"As 100 músicas mais ouvidas na Europa esta semana, do 100.º ao 1.º lugar.\n"
        f"Ranking calculado pelo {config.CHANNEL_NAME} a partir dos tops da Apple Music de {n_countries} países europeus.\n\n"
        "CAPÍTULOS\n" + "\n".join(f"{t} {name}" for t, name in chapters) + "\n\n"
        "RANKING COMPLETO\n"
    )
    tail = (
        "\n\nMúsica de fundo original. Subscreve para receberes o novo Top 100 todas as semanas.\n"
        "#top100 #europa #musica #charts #worldbeatradar"
    )
    lines, used = [], len(head) + len(tail)
    for song in sorted(ranking, key=lambda s: s["rank"]):
        line = f"{song['rank']}. {song['artist']} – {song['title']}"
        if used + len(line) + 1 > MAX_DESC:
            lines.append("…")
            break
        lines.append(line)
        used += len(line) + 1
    return head + "\n".join(lines) + tail


TAGS = ["top 100", "top 100 europa", "música", "charts", "músicas mais ouvidas", "hits", "world beat radar"]


def upload(video: Path, thumbnail: Path, title: str, description: str, privacy: str = config.PRIVACY) -> str:
    # Importações aqui dentro para o resto do projeto funcionar sem estas bibliotecas.
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": TAGS,
            "categoryId": "10",  # Música
            "defaultLanguage": "pt",
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  upload {int(status.progress() * 100)}%")
    video_id = response["id"]
    print(f"Vídeo enviado: https://youtu.be/{video_id}")

    try:  # a miniatura personalizada exige canal verificado; se falhar, o vídeo fica na mesma
        youtube.thumbnails().set(
            videoId=video_id, media_body=MediaFileUpload(str(thumbnail), mimetype="image/png")
        ).execute()
    except Exception as exc:  # noqa: BLE001
        print(f"Aviso: não consegui pôr a miniatura ({exc})")
    return video_id
