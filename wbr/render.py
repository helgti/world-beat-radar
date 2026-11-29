"""Geração dos slides, da miniatura e do vídeo final (Pillow + ffmpeg)."""

import colorsys
import io
import subprocess
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from . import config

W, H = config.VIDEO_SIZE
FONTS = config.ASSETS / "fonts"
WHITE = (255, 255, 255)
GREEN, RED, GRAY, GOLD = (34, 197, 94), (239, 68, 68), (148, 163, 184), (251, 191, 36)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


# ---------------------------------------------------------------- capas e fundos

def _placeholder(seed: int) -> Image.Image:
    """Capa de exemplo (modo --mock) ou de recurso quando a capa real não descarrega."""
    hue = (seed * 37 % 360) / 360
    c1 = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(hue, 0.7, 0.9))
    c2 = tuple(int(v * 255) for v in colorsys.hsv_to_rgb((hue + 0.15) % 1, 0.8, 0.45))
    t = np.linspace(0, 1, 600)
    grad = (t[:, None] + t[None, :]) / 2
    arr = np.stack([c1[i] * (1 - grad) + c2[i] * grad for i in range(3)], axis=2).astype("uint8")
    return Image.fromarray(arr, "RGB")


def get_cover(song: dict) -> Image.Image:
    art = song.get("art", "")
    if art.startswith("mock:"):
        return _placeholder(int(art.split(":")[1]))
    for url in (art.replace("100x100", "600x600"), art):
        if not url:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "WorldBeatRadar/1.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            return Image.open(io.BytesIO(data)).convert("RGB")
        except Exception:  # noqa: BLE001
            continue
    return _placeholder(song.get("rank", 1))


def accent_from(cover: Image.Image) -> tuple[int, int, int]:
    r, g, b = cover.resize((1, 1), Image.LANCZOS).getpixel((0, 0))
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    r, g, b = colorsys.hsv_to_rgb(h, max(s, 0.55), max(v, 0.92))
    return int(r * 255), int(g * 255), int(b * 255)


def gradient_bg() -> Image.Image:
    top, bottom = np.array([12, 16, 44]), np.array([58, 22, 92])
    t = np.linspace(0, 1, H)[:, None, None]
    arr = (top * (1 - t) + bottom * t) * np.ones((H, W, 3))
    return Image.fromarray(arr.astype("uint8"), "RGB")


def blurred_bg(cover: Image.Image, darkness: float = 0.38) -> Image.Image:
    small = cover.resize((480, 480), Image.LANCZOS)
    top = (480 - 270) // 2
    small = small.crop((0, top, 480, top + 270)).filter(ImageFilter.GaussianBlur(14))
    bg = small.resize((W, H), Image.BICUBIC)
    return ImageEnhance.Brightness(bg).enhance(darkness)


def rounded_cover(cover: Image.Image, size: int, radius: int = 36) -> Image.Image:
    img = cover.resize((size, size), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size, size), radius, fill=255)
    img.putalpha(mask)
    return img


def new_draw(img: Image.Image) -> ImageDraw.ImageDraw:
    """Desenho sobre imagem RGB com suporte a transparência (cores RGBA misturam com o fundo)."""
    return ImageDraw.Draw(img, "RGBA")


def paste_with_shadow(base: Image.Image, cover: Image.Image, xy: tuple[int, int], size: int) -> Image.Image:
    """Cola a capa com sombra e devolve uma nova imagem RGB."""
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (xy[0], xy[1] + 24, xy[0] + size, xy[1] + size + 24), 36, fill=(0, 0, 0, 170)
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    out = base.convert("RGBA")
    out.alpha_composite(shadow)
    out.alpha_composite(rounded_cover(cover, size), xy)
    return out.convert("RGB")


# ---------------------------------------------------------------- texto

def _wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=f) <= max_w:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = word
        while draw.textlength(cur, font=f) > max_w and len(cur) > 1:   # palavra gigante / sem espaços
            cut = len(cur)
            while cut > 1 and draw.textlength(cur[:cut], font=f) > max_w:
                cut -= 1
            lines.append(cur[:cut])
            cur = cur[cut:]
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, font_name, max_w, max_lines, start, minimum):
    size = start
    while size >= minimum:
        f = font(font_name, size)
        lines = _wrap(draw, text, f, max_w)
        if len(lines) <= max_lines:
            return f, lines
        size -= 4
    f = font(font_name, minimum)
    lines = _wrap(draw, text, f, max_w)[:max_lines]
    while lines and draw.textlength(lines[-1] + "…", font=f) > max_w and len(lines[-1]) > 1:
        lines[-1] = lines[-1][:-1]
    lines[-1] += "…"
    return f, lines


def draw_lines(draw, lines, f, x, y, fill, spacing=1.12) -> int:
    for line in lines:
        draw.text((x, y), line, font=f, fill=fill)
        y += int(f.size * spacing)
    return y


def week_label() -> tuple[int, int]:
    year, week, _ = date.today().isocalendar()
    return year, week


def draw_header(draw, right_text: str) -> None:
    draw.text((150, 56), "WORLD BEAT RADAR", font=font("Inter-ExtraBold.otf", 36), fill=WHITE)
    f = font("Inter-Medium.otf", 32)
    draw.text((W - 150 - draw.textlength(right_text, font=f), 60), right_text, font=f, fill=(255, 255, 255, 200))


def draw_badge(draw, x: int, y: int, move) -> int:
    """Desenha 'sobe/desce/igual/novo'. Devolve a largura usada (0 se não houver)."""
    if move == "na":
        return 0
    f = font("Inter-Bold.otf", 42)
    if move is None:
        text, color, tri = "NOVO", GOLD, None
    elif move > 0:
        text, color, tri = str(move), GREEN, "up"
    elif move < 0:
        text, color, tri = str(-move), RED, "down"
    else:
        text, color, tri = "=", GRAY, None
    tw = draw.textlength(text, font=f)
    pad, h, tri_w = 30, 80, 38
    w = int(pad * 2 + tw + (tri_w + 14 if tri else 0))
    draw.rounded_rectangle((x, y, x + w, y + h), 40, fill=color)
    tx = x + pad
    if tri:
        cy = y + h // 2
        if tri == "up":
            pts = [(tx, cy + 15), (tx + tri_w, cy + 15), (tx + tri_w / 2, cy - 17)]
        else:
            pts = [(tx, cy - 15), (tx + tri_w, cy - 15), (tx + tri_w / 2, cy + 17)]
        draw.polygon(pts, fill=(255, 255, 255))
        tx += tri_w + 14
    draw.text((tx, y + 14), text, font=f, fill=(30, 20, 0) if move is None else (255, 255, 255))
    return w


# ---------------------------------------------------------------- slides

def song_slide(song: dict, n_countries: int) -> Image.Image:
    cover = get_cover(song)
    accent = accent_from(cover)
    img = blurred_bg(cover)
    draw = new_draw(img)
    year, week = week_label()
    draw_header(draw, f"TOP 100 EUROPA  ·  SEMANA {week}")

    size = 620
    img = paste_with_shadow(img, cover, (150, 230), size)
    draw = new_draw(img)

    x, max_w = 860, W - 860 - 150
    rank_font = font("Inter-ExtraBold.otf", 250)
    rank_text = f"#{song['rank']}"
    draw.text((x - 8, 150), rank_text, font=rank_font, fill=accent)
    rank_w = draw.textlength(rank_text, font=rank_font)
    draw_badge(draw, int(x + rank_w + 40), 300, song["move"])

    f_title, title_lines = fit_text(draw, song["title"], "Inter-ExtraBold.otf", max_w, 2, 84, 48)
    y = draw_lines(draw, title_lines, f_title, x, 490, WHITE)
    f_artist, artist_lines = fit_text(draw, song["artist"], "Inter-Medium.otf", max_w, 2, 48, 34)
    y = draw_lines(draw, artist_lines, f_artist, x, y + 8, (255, 255, 255, 215))

    chip = "N.º 1 DA SEMANA NA EUROPA" if song["rank"] == 1 else f"No top de {song['countries']} países"
    f_chip = font("Inter-Bold.otf", 34)
    cw = draw.textlength(chip, font=f_chip)
    cy = max(y + 40, 740)
    draw.rounded_rectangle((x, cy, x + cw + 56, cy + 68), 34, fill=(255, 255, 255, 38))
    draw.text((x + 28, cy + 13), chip, font=f_chip, fill=WHITE)

    # barra de progresso 100 -> 1
    bx0, bx1, by = 150, W - 150, 985
    draw.rounded_rectangle((bx0, by, bx1, by + 10), 5, fill=(255, 255, 255, 60))
    frac = (101 - song["rank"]) / 100
    draw.rounded_rectangle((bx0, by, bx0 + max(int((bx1 - bx0) * frac), 12), by + 10), 5, fill=accent)
    f_small = font("Inter-Medium.otf", 26)
    draw.text((bx0, by + 24), "100", font=f_small, fill=(255, 255, 255, 170))
    draw.text((bx1 - draw.textlength("1", font=f_small), by + 24), "1", font=f_small, fill=(255, 255, 255, 170))
    return img


def intro_slide(n_countries: int) -> Image.Image:
    img = gradient_bg()
    draw = new_draw(img)
    year, week = week_label()
    draw_header(draw, "")
    f1, f2 = font("Inter-ExtraBold.otf", 300), font("Inter-ExtraBold.otf", 170)
    for text, f, y, fill in (("TOP 100", f1, 230, WHITE), ("EUROPA", f2, 520, GOLD)):
        draw.text(((W - draw.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)
    sub = f"SEMANA {week}  ·  {year}"
    fs = font("Inter-Bold.otf", 52)
    draw.text(((W - draw.textlength(sub, font=fs)) / 2, 790), sub, font=fs, fill=WHITE)
    note = f"As músicas mais ouvidas em {n_countries} países europeus"
    fn = font("Inter-Medium.otf", 36)
    draw.text(((W - draw.textlength(note, font=fn)) / 2, 880), note, font=fn, fill=(255, 255, 255, 190))
    return img


def outro_slide(n_countries: int) -> Image.Image:
    img = gradient_bg()
    draw = new_draw(img)
    draw_header(draw, "")
    lines = (
        ("Gostaste do ranking?", font("Inter-ExtraBold.otf", 110), 300, WHITE),
        ("Subscreve para ver o novo Top 100", font("Inter-Bold.otf", 64), 470, GOLD),
        ("todas as semanas.", font("Inter-Bold.otf", 64), 550, GOLD),
    )
    for text, f, y, fill in lines:
        draw.text(((W - draw.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)
    credit = (
        f"Ranking calculado pelo World Beat Radar com os tops da Apple Music de {n_countries} países europeus.\n"
        "Música de fundo original."
    )
    fc = font("Inter-Medium.otf", 30)
    y = 860
    for line in credit.split("\n"):
        draw.text(((W - draw.textlength(line, font=fc)) / 2, y), line, font=fc, fill=(255, 255, 255, 170))
        y += 44
    return img


def thumbnail(top_song: dict, n_countries: int) -> Image.Image:
    tw, th = 1280, 720
    cover = get_cover(top_song)
    small = cover.resize((320, 320), Image.LANCZOS)
    bg = small.resize((tw, tw), Image.BICUBIC).crop((0, (tw - th) // 2, tw, (tw - th) // 2 + th))
    bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(12))).enhance(0.4)
    draw = new_draw(bg)
    _, week = week_label()
    draw.text((60, 50), "WORLD BEAT RADAR", font=font("Inter-ExtraBold.otf", 34), fill=WHITE)
    def fitted(text: str, start: int, max_w: int = 590) -> ImageFont.FreeTypeFont:
        size = start
        while size > 24 and draw.textlength(text, font=font("Inter-ExtraBold.otf", size)) > max_w:
            size -= 4
        return font("Inter-ExtraBold.otf", size)

    draw.text((52, 135), "TOP 100", font=fitted("TOP 100", 190), fill=WHITE)
    draw.text((56, 330), "EUROPA", font=fitted("EUROPA", 128), fill=GOLD)
    draw.rounded_rectangle((60, 500, 470, 580), 40, fill=GOLD)
    draw.text((92, 512), f"SEMANA {week}", font=font("Inter-ExtraBold.otf", 46), fill=(30, 20, 0))
    f, lines = fit_text(draw, f"N.º 1: {top_song['title']}", "Inter-Bold.otf", 560, 2, 40, 28)
    draw_lines(draw, lines, f, 60, 610, (255, 255, 255, 230), spacing=1.1)
    size = 520
    return paste_with_shadow(bg, cover, (tw - size - 70, 100), size)


# ---------------------------------------------------------------- vídeo

def _fmt(seconds: float) -> str:
    s = int(seconds)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def duration_for(rank: int) -> float:
    if rank == 1:
        return config.SECONDS_NUMBER_ONE
    return config.SECONDS_PER_TOP10 if rank <= 10 else config.SECONDS_PER_SONG


def make_video(ranking: list[dict], n_countries: int, out_dir: Path, only_ranks: list[int] | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    slides_dir = out_dir / "slides"
    slides_dir.mkdir(exist_ok=True)

    plan: list[tuple[str, int | None, float]] = [("intro", None, config.SECONDS_INTRO)]
    for song in sorted(ranking, key=lambda s: -s["rank"]):
        if only_ranks is None or song["rank"] in only_ranks:
            plan.append(("song", song["rank"], duration_for(song["rank"])))
    plan.append(("outro", None, config.SECONDS_OUTRO))

    by_rank = {s["rank"]: s for s in ranking}
    files: list[tuple[Path, float]] = []
    starts: dict[str, float] = {}
    t = 0.0
    for i, (kind, rank, dur) in enumerate(plan):
        path = slides_dir / f"s_{i:03d}.png"
        if kind == "intro":
            img = intro_slide(n_countries)
        elif kind == "outro":
            img = outro_slide(n_countries)
        else:
            img = song_slide(by_rank[rank], n_countries)
            starts[f"r{rank}"] = t
        img.save(path, compress_level=1)
        files.append((path, dur))
        t += dur
        if i % 10 == 0:
            print(f"  slide {i + 1}/{len(plan)}")
    total = t

    concat = out_dir / "slides.txt"
    lines = []
    for path, dur in files:
        lines.append(f"file '{path.as_posix()}'")
        lines.append(f"duration {dur}")
    lines.append(f"file '{files[-1][0].as_posix()}'")
    concat.write_text("\n".join(lines), encoding="utf-8")

    video = out_dir / "top100_europa.mp4"
    music = config.ASSETS / "music.mp3"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat),
        "-stream_loop", "-1", "-i", str(music),
        "-vf", f"fps={config.FPS},format=yuv420p",
        "-af", f"volume=1.5,alimiter=limit=0.9,afade=t=in:d=1.5,afade=t=out:st={max(total - 3, 0):.2f}:d=3",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(video),
    ]
    subprocess.run(cmd, check=True)

    thumb = out_dir / "thumbnail.png"
    thumbnail(by_rank.get(1) or ranking[0], n_countries).save(thumb)

    chapters = [("0:00", "Introdução")]
    for hi in range(100, 10, -10):          # 100-91, 90-81, ..., 20-11
        key = f"r{hi}"
        if key in starts:
            chapters.append((_fmt(starts[key]), f"Posições {hi} a {hi - 9}"))
    if "r10" in starts:
        chapters.append((_fmt(starts["r10"]), "Top 10"))
    if "r1" in starts:
        chapters.append((_fmt(starts["r1"]), "O N.º 1 da semana"))
    return {"video": video, "thumbnail": thumb, "chapters": chapters, "seconds": total}
