#!/usr/bin/env python3
"""Kontrola lokalnej kroniki przed publikacją. Bez połączenia z siecią."""
import csv
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
from eksport import ROOT, Export, parse

errors = []


def require(condition, note):
    if not condition:
        errors.append(note)


def nodes(tree, tag):
    return tree.find_all(lambda n: n.tag == tag)


pages = {file: parse(ROOT / file) for file in ("index.html", "opowiesc.html")}
ids = {}
for file, page in pages.items():
    all_ids = [n.attrs["id"] for n in page.find_all(lambda n: "id" in n.attrs)]
    ids[file] = set(all_ids)
    for value, n in Counter(all_ids).items():
        require(n == 1, f"{file} — powtórzony identyfikator {value}")

index = pages["index.html"]
story = pages["opowiesc.html"]
book = Export(index)
sources = book.sources()
require([n for n, *_ in sources] == list(range(1, len(sources) + 1)), "Nieciągła numeracja źródeł")
for file, page in pages.items():
    for node in page.find_all(lambda n: "src" in n.attrs or "href" in n.attrs):
        link = node.attrs.get("src") or node.attrs["href"]
        url = urlsplit(link)
        if url.scheme or url.netloc:
            continue
        path = unquote(url.path) or file
        require((ROOT / path).is_file(), f"{file} — brak pliku {path}")
        target = unquote(url.fragment)
        if target:
            require(target in ids.get(path, set()), f"{file} — brak kotwicy {link}")
        if node.tag == "a" and target.startswith("ref-"):
            key = target[4:]
            num = book.src.get(key, (None,))[0]
            require(node.text().strip("[] ") == str(num), f"{file} — numer odsyłacza {link}")
            if file == "index.html":
                require(node.attrs.get("data-ref") == key, f"{file} — data-ref {link}")
    for image in nodes(page, "img"):
        require("alt" in image.attrs, f"{file} — brak alt przy {image.attrs.get('src')}")
for asset in re.findall(r'url\((assets/[^)]+)\)', (ROOT / 'style.css').read_text(encoding="utf-8")):
    require((ROOT / asset).is_file(), "Brak zasobu " + asset)

figures = [n.attrs.get("id") for n in nodes(index, "figure")]
thumbs = ["doc-" + n.attrs["data-doc"] for n in nodes(index, "button") if "thumb" in n.cls()]
require(thumbs == figures, "Kolejność czytelni i ilustracji jest różna")
chapters = [n.attrs["id"] for n in nodes(story, "section") if "ch" in n.cls()]
toc = story.find(lambda n: n.attrs.get("id") == "spis")
require(["#" + k for k in chapters] == [n.attrs["href"] for n in nodes(toc, "a")],
        "Spis rozdziałów nie odpowiada opowieści")
with (ROOT / "Zrodla.csv").open(newline="", encoding="utf-8-sig") as file:
    rows = list(csv.reader(file, delimiter=";"))[1:]
expected = [[str(n), typ, title, re.sub(r"\*+", "", desc), chk, url]
            for n, typ, title, desc, chk, url in sources]
require(rows == expected, "Odśwież Zrodla.csv przez eksport.py")
require((ROOT / "Kronika.md").read_text(encoding="utf-8") == book.markdown(),
        "Odśwież Kronika.md przez eksport.py")
if errors:
    raise SystemExit("\n".join(errors))
print(f"OK — {len(sources)} źródeł, {len(figures)} ilustracji, {len(chapters)-2} rozdziałów oraz prolog i epilog.")
