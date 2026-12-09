# -*- coding: utf-8 -*-
"""Тиждень 15: «сім стилів однією родиною» (build_story_v13).

Ярик 09.12: «каждый день в новом стиле перекликающемся и внутри дня все не
шаблонное. Применяя подход как мы только что делали пост». Підхід поста:
модель (Nano Banana Pro) малює графічний кадр цілком, а текст набираємо самі
на матовому склі — скло ще й ховає криві написи на упаковці.

Родина днів: одна палітра (шавлія, лісовий зелений, крем) + свій акцент дня,
одна скляна картка й шрифт Inter. Техніка малювання щодня своя (STYLES).
Шість кадрів дня — шість різних композицій (LAYOUTS), картка щоразу в
іншому місці (поле card у файлі дня). Людей у кадрі немає.

    python build_story_v13.py ../content/day15_balzam.yaml
    python build_story_v13.py ../content/day15_balzam.yaml --only dawn,noon
    python build_story_v13.py ../content/day15_balzam.yaml --compose   # лише текст

Фон кладеться в out/<день>/bg_<key>.png і без потреби не перемальовується:
щоб перемалювати кадр, видали його фон.
"""
import html
import re
import sys
from pathlib import Path

from PIL import Image

import fullgen as F
import generate as gen
from build_story_v8 import load
from config import CONTENT_DIR, OUT_DIR
from render_html import data_uri, shot

# Pro у проєкті WDC віддає лише 1K (на 9:16 — 768×1376), imageSize ігнорує.
# Обрав Ярик 09.12 для поста; текст набираємо самі, тож йому 1K не шкодить.
F.IMAGE_MODEL = "gemini-3-pro-image"
W, H = 1080, 1920

# Техніка дня + акцент. Ключ — частина імені файлу після «day15_».
STYLES = {
    "balzam": ("#b8322a", "rowan red",
               "A trendy SOFT 3D CLAY render: matte clay-like 3D shapes, rounded pastel "
               "pedestals and arches, soft studio light, gentle soft shadows"),
    "chornobryvtsi": ("#e07a1f", "marigold orange",
                      "A bold RISOGRAPH COLLAGE: paper cut-outs with visible paper grain, "
                      "two-colour riso print look with halftone dots, torn paper edges and "
                      "a few pieces of masking tape"),
    "vitex": ("#8a6bb8", "soft lilac",
              "A contemporary BOTANICAL ENGRAVING plate: precise fine black line drawing "
              "with delicate hatching on cream paper, thin measuring rulers and "
              "registration marks, like a modern scientific poster"),
    "serenoa": ("#c98a1c", "warm amber",
                "A layered PAPER-CUT DIORAMA: many layers of cut coloured paper with soft "
                "shadows between them, giving depth like a shadow box"),
    "dlianoho": ("#b8912f", "muted gold",
                 "A modern BENTO-GRID editorial layout: rounded-corner tiles of different "
                 "sizes on a warm off-white background with thin gaps, each tile a moody "
                 "studio photograph"),
    "spektr": ("#1f8f86", "teal",
               "A clean UNDER-THE-MICROSCOPE look: glossy glass, liquid drops, petri "
               "dishes and round microscope views of cells, soft lab light"),
    "shiitake": ("#2e3f7a", "indigo",
                 "A JAPANESE WOODBLOCK PRINT style: flat colour areas, visible wood "
                 "grain texture, bold confident outlines and soft gradient skies"),
}
PALETTE = ("Colour palette: sage green, deep forest green and warm cream, with {acc} as the "
           "single accent colour.")
COMMON = (" Vertical 9:16 Instagram story, crisp high-end 2026 graphic design. Absolutely "
          "no text, letters, numbers or logos anywhere, except what is printed on the "
          "product package. No people, no hands. No red-and-white spotted mushrooms, no "
          "cannabis, no pills or capsules lying around. Never draw a leaf that could be "
          "mistaken for a cannabis leaf: no serrated leaflets fanning out from one point.")

# Композиція кадру. Порожня зона — під скляну картку (card.at у файлі дня).
LAYOUTS = {
    "scene": ("A wide illustrated scene filling the whole frame: {s}. The lower 40% of the "
              "frame is calm and simple, with no important details there."),
    # 30% виявилось мало: картка з текстом займає ~37% висоти, і 11.12 вона
    # накрила верх пачки чорнобривців разом із QR. Тепер пачка — нижче.
    "hero": ("The product package is the large hero in the LOWER 60% of the frame, "
             "upright, front facing the viewer, fully visible including its top: {s}. "
             "The top 40% of the frame is calm empty background with nothing in it."),
    "info": ("An infographic-like composition: {s}, drawn large on the right two thirds of "
             "the frame, with a few thin elegant callout lines ending in small round "
             "markers, WITHOUT any text. The left 40% of the frame is calm empty "
             "background."),
    "macro": ("An extreme close-up macro composition: {s}, filling the lower two thirds of "
              "the frame. The top 35% is calm, softly blurred background."),
    # Картка внизу разом із відступом під інтерфейс IG займає ~41% висоти.
    # На 35% вона 11.12 накрила низ пачки — тепер межа задана явно.
    "sell": ("The product package stands in the UPPER-MIDDLE part of the frame, medium "
             "size, fully visible, its top edge below the top 12% of the frame (the app "
             "header lives there) and its bottom edge no lower than the middle of the frame: "
             "{s}. The lower 45% of the frame is calm and simple, with nothing important."),
    "offer": ("An evening, darker and cosier version of the same style: {s}. The product "
              "package stands in the UPPER-MIDDLE part of the frame, fully visible, its "
              "top edge below the top 12% of the frame and its bottom edge no lower than "
              "the middle of the frame. The lower 45% of the "
              "frame is calm and dark."),
}
WITH_PACK = {"hero", "sell", "offer"}
PACK = (" The product package is copied EXACTLY from the attached photo — same shape, "
        "proportions, colours and label art: {p}. It stays a real photographic product "
        "(not restyled), appears exactly once, and its top is never cut off. Ignore the "
        "background and the glass stand of the photo.")


def flat(x) -> str:
    return " ".join(str(x).split())


def stem_of(path: Path) -> str:
    return path.stem.split("_", 1)[1]


# 10.12 лист горобини в кадрі вийшов як лист коноплі (зубчасті листочки
# віялом) — тому заборона стоїть у COMMON для всіх днів.
# Листя вітексу пальчасте й схоже на коноплю — для Meta це бан. Тому у
# вітексу малюємо лише колоски квітів, ягоди й гілки, без листя.
EXTRA = {"vitex": " Show NO leaves at all — only bare twigs, lavender flower spikes and "
                  "berries."}


def prompt(stem: str, p: dict, t: dict) -> str:
    acc, acc_word, tech = STYLES[stem]
    s = (tech + ". " + LAYOUTS[t["layout"]].format(s=flat(t["subject"])) + " "
         + PALETTE.format(acc=acc_word))
    if t["layout"] in WITH_PACK:
        s += PACK.format(p=flat(p["pack"]))
    return s + EXTRA.get(stem, "") + COMMON


# ------------------------------------------------------------ скляна картка
CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1920px;overflow:hidden;position:relative;
 font-family:'Inter',sans-serif;color:#1d3324}
.bg{position:absolute;inset:0;background:url('@BG@') center/cover}
.card{position:absolute;padding:34px 42px 34px;border-radius:38px;
 /* Ревʼю 10.12 двічі: крізь скло .48 під текстом проступали сірі розводи. */
 background:rgba(248,250,246,.62);
 backdrop-filter:blur(26px) saturate(1.15);-webkit-backdrop-filter:blur(26px) saturate(1.15);
 border:1.5px solid rgba(255,255,255,.75);
 box-shadow:0 26px 64px rgba(30,52,38,.22), inset 0 1px 0 rgba(255,255,255,.8)}
.card.dark{background:rgba(16,30,22,.46);border-color:rgba(255,255,255,.28);color:#f3efe4;
 box-shadow:0 26px 64px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.25)}
.pill{display:inline-flex;align-items:center;gap:10px;font-weight:600;font-size:21px;
 letter-spacing:.12em;text-transform:uppercase;padding:9px 18px;border-radius:99px;
 background:rgba(255,255,255,.74);color:#2c5a3a}
.dark .pill{background:rgba(255,255,255,.16);color:#f3efe4}
.dot{width:12px;height:12px;border-radius:50%;background:@ACC@}
h1{font-weight:800;font-size:58px;line-height:1.08;letter-spacing:-1.4px;margin:20px 0 16px}
p{font-size:35px;line-height:1.36;font-weight:500;color:#26402e}
.dark p{color:#e9e4d6}
/* Ревʼю 10.12: помаранчевий рядок на світлому склі читався погано —
   текст темний, кольором дня лише стрілка. */
.do{margin-top:22px;font-size:31px;font-weight:700;color:#24402e;display:flex;gap:12px}
.do i{font-style:normal;color:@ACC@}
.dark .do{color:#f6d9a8}
/* Ревʼю 10.12: індиго-стрілка й крапка на темній картці не видні. */
.dark .do i,.dark .dot{color:#f6d9a8;background-color:transparent}
.dark .dot{background:#f6d9a8}
ul{list-style:none;margin-top:4px}
li{font-size:35px;font-weight:500;padding:14px 0;border-top:1px solid rgba(29,51,36,.15);
 display:flex;justify-content:space-between}
.dark li{border-color:rgba(255,255,255,.18)}
li b{font-weight:800}
.side h1{font-size:50px}
.side p{font-size:32px}
"""

# Де стоїть картка. IG перекриває ~250 px згори й знизу — туди не лізти.
PLACES = {
    "bottom": "left:60px;right:60px;bottom:270px",
    "top": "left:60px;right:60px;top:250px",
    "center": "left:60px;right:60px;top:50%;transform:translateY(-50%)",
    "left": "left:56px;width:520px;top:@Y@px",
    "right": "right:56px;width:520px;top:@Y@px",
}


def nb(x: str) -> str:
    """Тире не переноситься на початок рядка: «край / — від» читалось погано."""
    # І число не відривається від слова: «у 1753 / році» виглядало зламаним.
    x = re.sub(r"(\d) ", "\\1\u00a0", flat(x).replace(" — ", "\u00a0— "))
    # «18– / 21 місяць» — діапазон не рветься на тире (word joiner).
    x = re.sub(r"(\d)–(\d)", "\\1\u2060–\u2060\\2", x)
    # «синьо- / зеленою» не рветься на дефісі; однолітерний прийменник
    # («у», «й», «з») не висить у кінці рядка.
    x = re.sub(r"(\w)-(\w)", "\\1\u2060-\u2060\\2", x)
    return re.sub(r"(?<!\S)(\w) ", "\\1\u00a0", x)


def card_html(p: dict, t: dict, acc: str) -> str:
    c = t.get("card") or {}
    at = c.get("at", "bottom")
    style = PLACES[at].replace("@Y@", str(c.get("y", 560)))
    if "y" in c and at in ("top", "bottom"):
        style = style.replace("top:250px", f"top:{c['y']}px").replace(
            "bottom:270px", f"bottom:{c['y']}px")
    cls = "card" + (" dark" if c.get("dark") else "") + (
        " side" if at in ("left", "right") else "")
    e = html.escape
    out = [f"<div class='{cls}' style='{style}'>",
           f"<span class=pill><i class=dot></i>{e(p['plaque'])}</span>",
           f"<h1>{e(nb(t['claim']))}</h1>"]
    if t.get("why"):
        out.append(f"<p>{e(nb(t['why']))}</p>")
    if t.get("extra"):
        rows = []
        for x in t["extra"].split("|"):
            k, _, v = x.partition(" — ")
            rows.append(f"<li><span>{e(k)}</span><b>{e(v)}</b></li>")
        out.append("<ul>" + "".join(rows) + "</ul>")
    if t.get("do"):
        out.append(f"<div class=do><i>→</i> {e(nb(t['do']))}</div>")
    return "".join(out) + "</div>"


def render(stem: str, p: dict, t: dict, bg: Path) -> str:
    acc = STYLES[stem][0]
    big = bg.with_name(bg.stem + "_1080.png")
    Image.open(bg).convert("RGB").resize((W, int(W * Image.open(bg).height
                                                  / Image.open(bg).width)),
                                         Image.LANCZOS).save(big)
    # shift: модель уперто ставить пакет вище, ніж просиш, і верх лягає під
    # картку. Тоді фон опускаємо на shift px, а згори тягнемо колір неба.
    shift = int(t.get("shift", 0))
    extra = ""
    if shift:
        r, g, b = Image.open(big).convert("RGB").resize((1, 1), Image.BOX,
                                                         (0, 0, W, 40)).getpixel((0, 0))
        extra = (f".bg{{background:rgb({r},{g},{b}) url('{data_uri(big)}') no-repeat "
                 f"center {shift}px/{W}px auto}}")
    return ("<!doctype html><html><head><meta charset='utf-8'>"
            "<link href='https://fonts.googleapis.com/css2?family=Inter:wght@400;500;"
            "600;700;800&display=swap' rel='stylesheet'><style>"
            + CSS.replace("@BG@", data_uri(big)).replace("@ACC@", acc) + extra
            + "</style></head><body><div class=bg></div>"
            + card_html(p, t, acc) + "</body></html>")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = Path(args[0] if args else CONTENT_DIR / "day15_balzam.yaml")
    stem = stem_of(path)
    p, items = load(path)
    only = sys.argv[sys.argv.index("--only") + 1].split(",") \
        if "--only" in sys.argv else None
    outdir = OUT_DIR / path.stem
    chk = outdir / "_chk"
    chk.mkdir(parents=True, exist_ok=True)
    # --flash: 3.1-flash у честному 2K. Pro в WDC дає лише 1K і кривить дрібний
    # текст етикетки («ЛІОВИК» на банці «Для нього», 10.12).
    if "--flash" in sys.argv:
        F.IMAGE_MODEL = "gemini-3.1-flash-image"
    tok = None if "--compose" in sys.argv else gen.token()
    for t in items:
        if only and t["slot"] not in only:
            continue
        bg = outdir / f"bg_{t['key']}.png"
        if not bg.exists() and tok:
            pr = prompt(stem, p, t)
            if t["layout"] in WITH_PACK:
                ok = F.draw_ref(pr, [OUT_DIR / "real" / "all" / p["ref"]], tok, bg,
                                aspect="9:16")
            else:
                ok = F.draw_raw(pr, tok, bg, aspect="9:16")
            print(("  ✔ фон " if ok else "  ✖ фон ") + t["key"], flush=True)
        if bg.exists():
            png = chk / f"{t['key']}.png"
            shot(render(stem, p, t, bg), png, w=W, h=H, wait=1800)
            Image.open(png).convert("RGB").save(outdir / f"{t['key']}.jpg", "JPEG",
                                                quality=92)
            print("  ✔ кадр", t["key"], flush=True)
    print("тека:", outdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
