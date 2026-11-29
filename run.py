"""Ponto de entrada: recolhe os tops, gera o vídeo e publica no YouTube.

Exemplos:
  python run.py                 # tudo (é o que o agendamento semanal corre)
  python run.py --no-upload     # gera o vídeo mas não publica
  python run.py --mock          # dados de exemplo, sem internet (para testar o visual)
  python run.py --mock --preview  # só alguns slides, para ver o aspeto rapidamente
"""

import argparse
import os
import sys

from wbr import charts, config, render, youtube


def mock_ranking() -> list[dict]:
    names = ["Amanhecer", "Αγάπη μου", "Любовь и ночь", "Neon Lights Over The Ocean (feat. Someone Famous)", "Fogo"]
    artists = ["Artista Exemplo", "Δημήτρης Παπαδόπουλος", "Исполнитель Тест", "The Very Long Band Name & Friends", "DJ Teste"]
    ranking = []
    for rank in range(1, 101):
        ranking.append({
            "key": f"mock{rank}", "rank": rank, "score": 3000 - rank * 20, "countries": max(31 - rank // 4, 3),
            "title": f"{names[rank % 5]} {rank}", "artist": artists[rank % 5],
            "art": f"mock:{rank}", "url": "",
            "move": ["na", 3, -2, 0, None][rank % 5] if rank % 2 else "na",
        })
    return ranking


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="usa dados de exemplo")
    ap.add_argument("--preview", action="store_true", help="só alguns slides")
    ap.add_argument("--no-upload", action="store_true", help="não publica no YouTube")
    args = ap.parse_args()

    if args.mock:
        ranking, n_countries = mock_ranking(), 31
        for s in ranking:
            s["move"] = [3, -2, 0, None, 7][s["rank"] % 5]
        ranking[0]["move"] = 2
    else:
        print("A recolher os tops por país…")
        ranking, n_countries = charts.build_ranking()

    print("A gerar o vídeo…")
    only = [100, 50, 10, 3, 1] if args.preview else None
    result = render.make_video(ranking, n_countries, config.OUT, only_ranks=only)
    print(f"Vídeo pronto: {result['video']} ({result['seconds'] / 60:.1f} min)")

    if args.mock or args.no_upload:
        print("Sem upload (modo de teste).")
        return 0

    for var in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"):
        if not os.environ.get(var):
            print(f"ERRO: falta a chave secreta {var}. Vê o SETUP.md.")
            return 1

    title = youtube.build_title()
    description = youtube.build_description(ranking, result["chapters"], n_countries)
    youtube.upload(result["video"], result["thumbnail"], title, description)
    charts.save_ranking(ranking, n_countries)   # só guarda depois de publicar com sucesso
    return 0


if __name__ == "__main__":
    sys.exit(main())
