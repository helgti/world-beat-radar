"""Teste da lógica da playlist com um YouTube simulado (não usa a rede).

Corre com:  python tests/test_playlist.py
"""

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wbr import config, playlist  # noqa: E402

time.sleep = lambda s: None   # sem esperas nos testes


class Req:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class HttpErr(Exception):
    def __init__(self, status, msg="erro"):
        super().__init__(msg)
        self.resp = type("R", (), {"status": status})()


class FakeYT:
    def __init__(self):
        self.searches = 0
        self.inserted: list[str] = []
        self.playlist_body = None
        self.flaky_once = {"vid_5_good"}   # dá 409 na primeira tentativa
        self.unavailable = {"vid_7_good"}  # dá 404 sempre

    # --- search / videos
    def search(self):
        outer = self

        class S:
            def list(self, part, q, type, videoCategoryId, maxResults):
                def run():
                    outer.searches += 1
                    n = int(q.split()[-1])           # a música chama-se "Song N"
                    return {"items": [
                        {"id": {"videoId": f"vid_{n}_cover"},
                         "snippet": {"title": f"Song {n} (Cover)", "channelTitle": "Random Guy"}},
                        {"id": {"videoId": f"vid_{n}_good"},
                         "snippet": {"title": f"Song {n}", "channelTitle": f"Artist {n} - Topic"}},
                        {"id": {"videoId": f"vid_{n}_long"},
                         "snippet": {"title": f"Song {n} 1 hour loop", "channelTitle": "Loops"}},
                    ]}
                return Req(run)
        return S()

    def videos(self):
        class V:
            def list(self, part, id):
                def run():
                    items = []
                    for vid in id.split(","):
                        long_ = vid.endswith("_long")
                        items.append({
                            "id": vid,
                            "contentDetails": {"duration": "PT1H0M0S" if long_ else "PT3M30S"},
                            "status": {"privacyStatus": "public", "embeddable": True},
                            "statistics": {"viewCount": "900000" if vid.endswith("_cover") else "50000000"},
                        })
                    return {"items": items}
                return Req(run)
        return V()

    # --- playlists
    def playlists(self):
        outer = self

        class P:
            def insert(self, part, body):
                def run():
                    outer.playlist_body = body
                    return {"id": "PL_TEST"}
                return Req(run)
        return P()

    def playlistItems(self):
        outer = self

        class PI:
            def insert(self, part, body):
                def run():
                    vid = body["snippet"]["resourceId"]["videoId"]
                    if vid in outer.flaky_once:
                        outer.flaky_once.discard(vid)
                        raise HttpErr(409, "conflict")
                    if vid in outer.unavailable:
                        raise HttpErr(404, "videoNotFound")
                    outer.inserted.append(vid)
                    return {}
                return Req(run)
        return PI()


def make_ranking(n=100):
    return [{"key": f"k{r}", "rank": r, "title": f"Song {r}", "artist": f"Artist {r}", "move": "na"}
            for r in range(1, n + 1)]


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    playlist.CACHE_FILE = tmp / "video_ids.json"
    playlist.LOG_FILE = tmp / "playlists.json"
    config.DATA = tmp

    ranking = make_ranking()
    yt = FakeYT()

    # 1) escolhe o vídeo certo (Topic), não a cover nem o loop de 1 hora
    cache = playlist.resolve_videos(yt, ranking, {})
    assert all(cache[f"k{r}"]["id"] == f"vid_{r}_good" for r in range(1, 96)), "escolha errada"
    # 2) respeita o orçamento de pesquisas
    assert yt.searches == 95, yt.searches
    assert "k100" not in cache
    # 3) segunda passagem usa a cache e só pesquisa as que faltam (5)
    yt.searches = 0
    playlist.resolve_videos(yt, ranking, cache)
    assert yt.searches == 5, yt.searches
    assert all(cache[f"k{r}"]["id"] for r in range(1, 101))
    yt.searches = 0
    playlist.resolve_videos(yt, ranking, cache)
    assert yt.searches == 0, "devia usar só a cache"

    # 4) publica por ordem, repete o 409 e esquece o vídeo indisponível (404)
    result = playlist.publish_playlist(yt, ranking, cache, 31)
    assert result["playlist_id"] == "PL_TEST"
    assert result["added"] == 99 and result["failed"] == [7], result
    assert yt.inserted[0] == "vid_1_good" and yt.inserted[-1] == "vid_100_good"
    assert "vid_5_good" in yt.inserted, "o 409 devia ter sido repetido"
    order = [int(v.split("_")[1]) for v in yt.inserted]
    assert order == sorted(order), "fora de ordem"
    assert "k7" not in cache, "vídeo indisponível devia sair da cache"
    assert yt.playlist_body["status"]["privacyStatus"] == "public"
    assert "Top 100 Europa" in yt.playlist_body["snippet"]["title"]
    assert len(yt.playlist_body["snippet"]["description"]) < 5000

    # 5) registo da playlist
    playlist.log_playlist(result)
    assert "PL_TEST" in playlist.LOG_FILE.read_text(encoding="utf-8")

    # 6) pontuação: cover e loops perdem
    good = playlist.score_candidate(
        ranking[0], 0, {"title": "Song 1", "channelTitle": "Artist 1 - Topic"},
        {"contentDetails": {"duration": "PT3M"}, "statistics": {"viewCount": "1000000"}})
    cover = playlist.score_candidate(
        ranking[0], 0, {"title": "Song 1 (Cover)", "channelTitle": "Random"},
        {"contentDetails": {"duration": "PT3M"}, "statistics": {"viewCount": "1000000"}})
    assert good > cover + 5
    print("Todos os testes passaram.")


if __name__ == "__main__":
    main()
