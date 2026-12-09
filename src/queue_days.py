# -*- coding: utf-8 -*-
"""Постановка днів у чергу в заданому порядку.

queue_week прив'язує продукт до дня тижня: понеділок завжди їжовик,
неділя завжди шиїтаке. Через це старт у неділю відкривав тиждень із
шиїтаке, хоча починати треба з їжовика.

Тут порядок задається явно і кладеться на послідовні дати від старту.
День тижня більше ні на що не впливає — крім оферти, яку підставляє
build_day; вона теж їде разом зі своїм днем.

    python queue_days.py --start 2026-08-30
    python queue_days.py --start 2026-08-30 --order mane,chaga,spirulina
    python queue_days.py --show

Порядок за замовчуванням — від їжовика, як просив власник.
"""
import shutil
import subprocess
import sys
from datetime import datetime, timedelta

import yaml

import manifest as mf
from config import CONTENT_DIR, OUT_DIR

PENDING = OUT_DIR / "pending"
DEFAULTS = CONTENT_DIR / "defaults.yaml"
# Шиїтаке виведено з ротації 31.08.2026 на вимогу власника. Файли днів
# лишились у content, але в публікації не йдуть.
ORDER = ["mane", "chaga", "spirulina", "cordyceps", "ashwagandha", "reishi"]
# Третій набір — не гриби, а чаї й готові курси. Порядок від найширшого
# за попитом продукту до вужчого, щоб тиждень відкривався тим, що бере
# найбільше людей.
ORDER3 = ["osnova", "spokij", "tonus", "sonne", "ivan", "karpaty", "krasa"]
# Четвертий набір — «Топ продажів»: трави й формули в капсулах. Порядок
# погоджений з власником 12.09.2026, він же зашитий у поле day кожного
# файлу, бо оферта дня підбирається саме по ньому.
ORDER4 = ["triichatka", "men", "women", "ginkgo", "ginseng", "serenoa",
          "vitex"]
# Пʼятий набір — рідкісні гриби: традиція та історія кожного.
# Порядок погоджений із власником 20.09.2026.
ORDER5 = ["lysychka", "veselka", "maitake", "aharik", "trametes",
          "immunity", "khlorela"]
# Шостий набір — те, чого ще не постили: рідкі екстракти, чаї й готові
# курси. Порядок зашитий у поле day кожного файлу, бо по ньому
# підбирається оферта дня: mind=пн, gastro=вт, focus=ср, beauty=чт,
# heart=пт, intuit=сб, tea=нд.
ORDER6 = ["mind", "gastro", "focus", "beauty", "heart", "intuit", "tea"]
# Сьомий набір — традиція й історія, вайб «камінь». Зібраний 11.10.2026
# і відкладений: Ярик попросив спершу взяти те, чого ще не постили.
ORDER7 = ["maca", "tribulus", "ginseng", "ashwa", "chaha", "reishi",
          "shii"]
# Восьмий набір — товари, яких ще не було в сторіс. Порядок обрав Ярик
# 11.10.2026 і він зашитий у поле day кожного файлу, бо по ньому
# підбирається оферта дня.
ORDER8 = ["tremela", "omega", "dlianei", "detox", "serenoa", "osnova",
          "magniy"]
# Девʼятий набір — пʼять героїв вітрини нового сайту плюс чага й рейші,
# вайб «шалфей». Порядок погоджений з Яриком 19.10.2026: їжовик першим.
ORDER9 = ["mane", "triichatka", "cordyceps", "tremela", "ashwagandha",
          "chaga", "reishi"]
# Десятий набір — те, чого давно не було або не було ніколи (мака й
# трибулус), вайб «гербарій на шалфеї». Список погоджений з Яриком 25.10.
ORDER10 = ["maca", "spirulina", "maitake", "tribulus", "khlorela",
           "trametes", "aharik"]
# Одинадцятий набір — товари, обрані Яриком 01.11, подача «паперова картка».
# Рейші — день тижня 9, знятий 26.10 і так і не показаний, у новій подачі.
ORDER11 = ["ginkgo", "ginseng", "lysychka", "ivan", "cordyceps", "course",
           "reishi"]
ORDER12 = ["shiitake", "omega", "magniy", "osnova", "lypa", "sonne", "mind"]
ORDER13 = ["gastro", "inulin", "hepato", "nyrko", "limfo", "triich", "baza"]
ORDER14 = ["chaga", "reishi", "cordyceps", "mane", "dzherelo", "oberig", "osnova"]
ORDER15 = ["balzam", "chornobryvtsi", "vitex", "serenoa", "dlianoho", "spektr", "shiitake"]


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def frames(stem: str, prefix="day_") -> list:
    """Кадри одного дня в порядку слотів плюс оферта."""
    path = CONTENT_DIR / f"{prefix}{stem}.yaml"
    items = yaml.safe_load(path.read_text(encoding="utf-8"))["thoughts"]
    out = [(t["slot"], OUT_DIR / f"{prefix}{stem}" / f"{t['key']}.jpg",
            t.get("topic", "")) for t in items]
    out.append(("night", OUT_DIR / f"{prefix}{stem}" /
            f"{prefix}{stem}-offer.jpg",
                "Лісовик"))
    return out


def main() -> int:
    tok = mf.token()
    m = mf.load(tok)

    if "--show" in sys.argv:
        # Публікується «approved»; «pending» — стан ручного схвалення
        # через бота. Показувати лише pending означало звітувати
        # «у черзі 0» при сорока двох поставлених кадрах.
        q = sorted([i for i in m["items"]
                    if i["status"] in ("approved", "pending")],
                   key=lambda i: i["slot_start"])
        print(f"у черзі: {len(q)}")
        for i in q[:14]:
            print(f"  {i['slot_start'][:16]}  {i['id']}")
        return 0

    slots = yaml.safe_load(DEFAULTS.read_text(encoding="utf-8"))["slots"]
    prefix = ("day15_" if "--week15" in sys.argv else
              "day14_" if "--week14" in sys.argv else
              "day13_" if "--week13" in sys.argv else
              "day12_" if "--week12" in sys.argv else
              "day11_" if "--week11" in sys.argv else
              "day10_" if "--week10" in sys.argv else
              "day9_" if "--week9" in sys.argv else
              "day8_" if "--week8" in sys.argv else
              "day7_" if "--week7" in sys.argv else
              "day6_" if "--week6" in sys.argv else
              "day5_" if "--week5" in sys.argv else
              "day4_" if "--week4" in sys.argv else
              "day3_" if "--week3" in sys.argv else
              "day2_" if "--week2" in sys.argv else "day_")
    order = (arg("--order") or ",".join(
        ORDER15 if "--week15" in sys.argv else
        ORDER14 if "--week14" in sys.argv else
        ORDER13 if "--week13" in sys.argv else
        ORDER12 if "--week12" in sys.argv else
        ORDER11 if "--week11" in sys.argv else
        ORDER10 if "--week10" in sys.argv else
        ORDER9 if "--week9" in sys.argv else
        ORDER8 if "--week8" in sys.argv else
        ORDER7 if "--week7" in sys.argv else
        ORDER6 if "--week6" in sys.argv else
        ORDER5 if "--week5" in sys.argv else
        ORDER4 if "--week4" in sys.argv else
        ORDER3 if "--week3" in sys.argv else ORDER)).split(",")
    start = datetime.fromisoformat(
        arg("--start") or datetime.now(mf.KYIV).strftime("%Y-%m-%d"))
    start = start.replace(tzinfo=mf.KYIV)
    now = datetime.now(mf.KYIV)

    # Свіжий запуск не має спотикатись об уже поставлені кадри: старі
    # approved прибираємо, опубліковані лишаємо недоторканими.
    m["items"] = [i for i in m["items"] if i["status"] != "pending"]
    PENDING.mkdir(parents=True, exist_ok=True)

    queued = late = 0
    for n, stem in enumerate(order):
        date = start + timedelta(days=n)
        for slot, src, topic in frames(stem, prefix):
            if not src.exists():
                print(f"  ✖ {stem}/{slot}: немає файлу")
                continue
            sid = f"{date:%m%d}-{stem}-{slot}"
            w_start, w_end = mf.slot_window(date, slots[slot])
            if w_end < now:
                late += 1
                continue
            shutil.copy2(src, PENDING / f"{sid}.jpg")
            # push=False: 42 кадри дали б 42 коміти підряд. Файли лише
            # лягають в індекс, а відправляє їх разом із маніфестом той
            # самий git push наприкінці.
            url = mf.upload_media(PENDING / f"{sid}.jpg", tok, push=False)
            # status ОБОВʼЯЗКОВО передається явно. У mf.add за
            # замовчуванням стоїть «pending» — стан для ручного схвалення
            # через бота, а due() бере ТІЛЬКИ «approved». Саме через
            # пропущений тут параметр черга 30.08 не публікувалась узагалі,
            # тоді як queue_week.py працював: він передає його рядком 126.
            mf.add(m, {"id": sid, "theme": topic, "kind": "story"}, url,
                   w_start.isoformat(), w_end.isoformat(),
                   status="approved")
            print(f"  ✔ {w_start:%d.%m %H:%M}  {sid:26} {topic}")
            queued += 1

    mf.save(m, tok)
    print(f"\nу черзі: {queued}" + (f" | вікно вже минуло: {late}" if late else ""))

    # Черга живе не в цьому файлі, а на сервері: публікує GitHub Actions,
    # і бачить він тільки те, що запушене. 13.09 черга тижня простояла
    # ніч у локальному коміті — Actions відпрацював усі запуски успішно,
    # але бачив стару чергу й публікувати не мав чого. Тому відправка
    # тепер частина постановки, а не окремий крок, який можна забути.
    if queued and "--no-push" not in sys.argv:
        msg = f"queue: {prefix.rstrip('_')} від {start:%Y-%m-%d}, кадрів {queued}"
        for cmd in (["git", "add", "content/manifest.json", "media"],
                    ["git", "commit", "-q", "-m", msg],
                    ["git", "push", "-q"]):
            r = subprocess.run(cmd, cwd=str(CONTENT_DIR.parent),
                               capture_output=True, text=True)
            if r.returncode:
                print(f"  ✖ {' '.join(cmd[:2])}: "
                      f"{(r.stderr or r.stdout).strip()[:120]}")
                print("  ⚠ ЧЕРГА НЕ НА СЕРВЕРІ — відправ маніфест руками, "
                      "інакше публікації не буде")
                return 1
        print("  ✔ маніфест відправлено на сервер")
    return 0


if __name__ == "__main__":
    sys.exit(main())
