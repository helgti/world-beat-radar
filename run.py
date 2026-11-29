"""Ponto de entrada do World Beat Radar.

Por omissão: recolhe os tops europeus, encontra o vídeo de cada música no YouTube
e publica a playlist semanal Top 100 Europa. É o que o agendamento semanal corre.

Exemplos:
  python run.py                 # tudo: tops + vídeos + playlist publicada
  python run.py --no-publish    # encontra os vídeos mas NÃO cria a playlist (ensaio)
  python run.py --chart-only    # só mostra o ranking (não precisa de chaves do YouTube)
  python run.py --video --mock  # (opcional) gera um vídeo de ranking com dados de exemplo
"""

import argparse
import os
import sys

from wbr import charts, config, playlist, youtube


def need_secrets() -> bool:
    missing = [v for v in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(v)]
    for var in missing:
        print(f"ERRO: falta a chave secreta {var}. Vê o SETUP.md.")
    return bool(missing)


def run_playlist(args) -> int:
    print("A recolher os tops por país…", flush=True)
    ranking, n_countries = charts.build_ranking()

    if args.chart_only:
        print(f"\nTop 15 Europa ({n_countries} países):")
        for s in ranking[:15]:
            print(f"{s['rank']:>3}. {s['artist']} – {s['title']}  ({s['countries']} países)")
        return 0

    if need_secrets():
        return 1
    yt = youtube.get_client()

    print("A procurar os vídeos no YouTube…", flush=True)
    cache = playlist.load_cache()
    try:
        playlist.resolve_videos(yt, ranking, cache)
    finally:
        playlist.save_cache(cache)     # guarda sempre, mesmo que algo falhe a seguir

    found = sum(1 for s in ranking if cache.get(s["key"], {}).get("id"))
    print(f"Vídeos encontrados: {found}/100", flush=True)
    if args.no_publish:
        print("Ensaio: não criei a playlist.")
        return 0
    if found < config.MIN_RESOLVED:
        print(f"ERRO: só {found} vídeos encontrados (mínimo {config.MIN_RESOLVED}). Não publico uma playlist incompleta.")
        return 1

    result = playlist.publish_playlist(yt, ranking, cache, n_countries)
    playlist.save_cache(cache)
    playlist.log_playlist(result)
    charts.save_ranking(ranking, n_countries)   # só guarda depois de publicar com sucesso
    return 0


def mock_ranking() -> list[dict]:
    names = ["Amanhecer", "Αγάπη μου", "Любовь и ночь", "Neon Lights Over The Ocean (feat. Someone Famous)", "Fogo"]
    artists = ["Artista Exemplo", "Δημήτρης Παπαδόπουλος", "Исполнитель Тест", "The Very Long Band Name & Friends", "DJ Teste"]
    return [{
        "key": f"mock{rank}", "rank": rank, "score": 3000 - rank * 20, "countries": max(31 - rank // 4, 3),
        "title": f"{names[rank % 5]} {rank}", "artist": artists[rank % 5], "art": f"mock:{rank}", "url": "",
        "move": [3, -2, 0, None, 7][rank % 5],
    } for rank in range(1, 101)]


def run_video(args) -> int:
    """Opcional: gera um vídeo de ranking (não publica)."""
    from wbr import render      # só aqui, porque precisa de Pillow/numpy/ffmpeg

    if args.mock:
        ranking, n_countries = mock_ranking(), 31
    else:
        ranking, n_countries = charts.build_ranking()
    only = [100, 50, 10, 3, 1] if args.preview else None
    result = render.make_video(ranking, n_countries, config.OUT, only_ranks=only)
    print(f"Vídeo pronto: {result['video']} ({result['seconds'] / 60:.1f} min)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chart-only", action="store_true", help="só mostra o ranking")
    ap.add_argument("--no-publish", action="store_true", help="encontra os vídeos mas não cria a playlist")
    ap.add_argument("--video", action="store_true", help="modo opcional: gerar vídeo de ranking")
    ap.add_argument("--mock", action="store_true", help="(vídeo) dados de exemplo")
    ap.add_argument("--preview", action="store_true", help="(vídeo) só alguns slides")
    args = ap.parse_args()
    return run_video(args) if args.video else run_playlist(args)


if __name__ == "__main__":
    sys.exit(main())
