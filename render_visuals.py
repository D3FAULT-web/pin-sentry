"""Render the blueprint and a terminal replay from the local CLI."""
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
NAVY, MINT, WHITE, MUTED, GOLD = "#081626", "#54e4d1", "#edf5ff", "#91acc5", "#ffc16b"


def face(size, bold=False):
    for name in (["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"] if bold else
                 ["DejaVuSansMono.ttf", "consola.ttf", "Menlo.ttc", "Courier New.ttf"]):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def label(draw, x, y, text, size, color, bold=False):
    draw.text((x, y), text, font=face(size, bold), fill=color)


def cover():
    im = Image.new("RGB", (1600, 900), NAVY)
    d = ImageDraw.Draw(im)
    for x in range(0, 1600, 50):
        d.line((x, 0, x, 900), "#10283d")
    for y in range(0, 900, 50):
        d.line((0, y, 1600, y), "#10283d")
    label(d, 100, 104, "[OPEN-SOURCE SECURITY SYSTEM]", 27, MINT)
    label(d, 90, 243, "Pin Sentry", 134, WHITE, True)
    label(d, 100, 454, "CI/CD Verification Daemon", 52, WHITE, True)
    label(d, 102, 557, "Secret indicators / Dependency pins / Drift", 29, MUTED)
    for i, tag in enumerate(["Python 3.12", "FastAPI", "Typer", "Docker"]):
        x = 100 + i * 212
        d.rounded_rectangle((x, 719, x+191, 776), 12, "#112e41", "#25566b")
        d.text((x+95, 747), tag, font=face(22), anchor="mm", fill=MINT)
    for i, color in enumerate([MINT, GOLD, MINT]):
        y = 265 + 180*i
        d.line([(1000, y), (1130, y), (1280, 445), (1500, 445)], MINT, 4)
        d.rounded_rectangle((984, y-23, 1030, y+23), 10, color)
    for r in (157, 130, 95):
        d.ellipse((1320-r, 445-r, 1320+r, 445+r), NAVY, MINT, 3)
    d.line([(1274, 446), (1308, 480), (1376, 405)], MINT, 13)
    im.save(ROOT / "cover_article.png")


def replay():
    args = ["cli.py", "verify", "--simulate"]
    result = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True,
                            encoding="utf-8", env={**__import__("os").environ, "PYTHONUTF8": "1", "NO_COLOR": "1"})
    assert result.returncode == 1 and "4 findings" in result.stdout
    rows = result.stdout[result.stdout.index("BLOCK"):].splitlines()
    cmd = "$ python " + " ".join(args)
    frames = []
    for i in range(49):
        im = Image.new("RGB", (1080, 570), NAVY)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 1080, 68), "#10293c")
        label(d, 44, 21, "PIN SENTRY   /   SYNTHETIC RELEASE", 21, MINT)
        label(d, 44, 100, cmd[:2*i], 28, WHITE)
        if i >= 17:
            d.rounded_rectangle((44, 163, 44+int(978*min(1,(i-16)/14)), 171), 4, MINT)
        for j, row in enumerate(rows):
            if i >= 31 + j*3:
                label(d, 44, 205+j*53, row, 25, GOLD if not j else WHITE)
        frames.append(im)
    frames[0].save(ROOT / "cli_demo.gif", save_all=True, append_images=frames[1:],
                   duration=[65]*48+[2400], loop=0)


if __name__ == "__main__":
    cover()
    replay()
