#!/usr/bin/env python3
"""Eksport kopii redakcyjnych z index.html.

Tworzy na nowo Kronika.md (tekst) i Zrodla.csv (spis źródeł), żeby nie trzeba
było przepisywać zmian ręcznie. Źródłem prawdy jest index.html.

Użycie (z katalogu repozytorium):  python3 narzedzia/eksport.py
Wymaga tylko biblioteki standardowej Pythona 3.
"""
import csv
import io
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOID = {"img", "br", "meta", "link", "input", "hr", "path", "circle", "rect", "line", "use", "pattern", "stop"}


class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.parent, self.kids = tag, dict(attrs or {}), parent, []

    def cls(self):
        return (self.attrs.get("class") or "").split()

    def find_all(self, pred):
        out = []
        for k in self.kids:
            if isinstance(k, Node):
                if pred(k):
                    out.append(k)
                out.extend(k.find_all(pred))
        return out

    def find(self, pred):
        r = self.find_all(pred)
        return r[0] if r else None

    def children(self, tag=None):
        return [k for k in self.kids if isinstance(k, Node) and (tag is None or k.tag == tag)]

    def text(self):
        return "".join(k if isinstance(k, str) else k.text() for k in self.kids)


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def parse(path):
    t = Tree()
    t.feed(path.read_text(encoding="utf-8"))
    return t.root


def squash(s):
    return re.sub(r"[ \t\r\n]+", " ", s)


class Export:
    def __init__(self, root):
        self.root = root
        self.src = {}  # klucz -> (numer, adres)
        for li in root.find_all(lambda n: n.tag == "li" and n.attrs.get("id", "").startswith("ref-")):
            num = int(re.match(r"\s*(\d+)", li.find(lambda n: n.tag == "label").text()).group(1))
            a = li.find(lambda n: n.tag == "a")
            self.src[li.attrs["id"][4:]] = (num, a.attrs.get("href", ""))

    # --- tekst w wierszu -------------------------------------------------
    def inline(self, node, skip=()):
        out = []
        for k in node.kids:
            if isinstance(k, str):
                out.append(k)
                continue
            if k in skip or k.tag in ("svg", "button", "img"):
                continue
            if k.tag == "sup":
                refs = [a.attrs["data-ref"] for a in k.find_all(lambda n: n.tag == "a" and "data-ref" in n.attrs)]
                if refs:
                    out.append("".join(" [%d](%s)" % self.src[r] for r in refs))
                else:
                    out.append("^" + self.inline(k))
                continue
            inner = self.inline(k)
            if k.tag in ("i", "em") and inner.strip():
                out.append("*%s*" % inner.strip())
            elif k.tag in ("b", "strong") and inner.strip():
                out.append("**%s**" % inner.strip())
            elif k.tag == "a" and k.attrs.get("href", "").startswith("http"):
                out.append("[%s](%s)" % (inner.strip(), k.attrs["href"]))
            elif k.tag == "br":
                out.append(" ")
            else:
                out.append(inner)
        return squash("".join(out)).strip() if node.tag != "__raw" else "".join(out)

    def table(self, tb):
        lines = []
        cap = tb.find(lambda n: n.tag == "caption")
        if cap:
            lines += ["*%s*" % self.inline(cap), ""]
        rows = tb.find_all(lambda n: n.tag == "tr")
        for i, tr in enumerate(rows):
            cells = [self.inline(c).replace("|", "\\|") for c in tr.children() if c.tag in ("th", "td")]
            lines.append("| " + " | ".join(cells) + " |")
            if i == 0:
                lines.append("|" + "---|" * len(cells))
        return lines + [""]

    # --- bloki -----------------------------------------------------------
    def block(self, n, out, level=3):
        c = n.cls()
        if n.tag in ("h2", "h3", "h4"):
            out += ["#" * {"h2": 2, "h3": level, "h4": level + 1}[n.tag] + " " + self.inline(n), ""]
        elif n.tag == "p":
            txt = self.inline(n)
            if txt:
                out += [txt, ""]
        elif n.tag == "figure":
            img = n.find(lambda x: x.tag == "img")
            cap = n.find(lambda x: x.tag == "figcaption")
            title = cap.find(lambda x: x.tag == "strong") if cap else None
            out += ["![%s](%s)" % (self.inline(title) if title else img.attrs.get("alt", ""), img.attrs.get("src", "")), ""]
            if cap:
                out += [self.inline(cap, skip=(title,)), ""]
        elif n.tag == "aside":
            h = n.find(lambda x: x.tag == "h4")
            if h:
                out.append("> **%s**  " % self.inline(h))
            out += ["> " + self.inline(n, skip=(h,)), ""]
        elif n.tag == "blockquote":
            out += ["> " + self.inline(n), ""]
        elif n.tag == "table":
            out += self.table(n)
        elif n.tag in ("ul", "ol"):
            for li in n.children("li"):
                out.append("- " + self.inline(li))
            out.append("")
        elif n.tag == "div" and "stat" in c:
            cells = n.children("div")
            labels = [self.inline(d, skip=(d.find(lambda x: x.tag == "b"),)) for d in cells]
            vals = [self.inline(d.find(lambda x: x.tag == "b")) for d in cells]
            out += ["| " + " | ".join(labels) + " |", "|" + "---:|" * len(cells), "| " + " | ".join(vals) + " |", ""]
        elif n.tag == "div" and "cal" in c:
            for d in n.children("div"):
                a, sp = d.find(lambda x: x.tag == "a"), d.find(lambda x: x.tag == "span")
                out += ["**%s** — %s" % (self.inline(a), self.inline(sp)), ""]
        elif n.tag == "div" and "people" in c:
            for a in n.children("a"):
                b, sp = a.find(lambda x: x.tag == "b"), a.find(lambda x: x.tag == "span")
                out += ["**%s** — %s" % (self.inline(b), self.inline(sp)), ""]
        elif n.tag == "div" and "place" in c:
            h, em = n.find(lambda x: x.tag == "h3"), n.find(lambda x: x.tag == "em")
            out += ["### %s (%s)" % (self.inline(h), self.inline(em)), ""]
            for p in n.children("p"):
                out += [self.inline(p), ""]
        elif n.tag == "details" and "stop" in c:
            label=n.find(lambda x: x.tag=="summary")
            de=n.find(lambda x: x.tag=="em")
            out += ["### %s (%s)" % (self.inline(label, skip=tuple(label.children("span"))), self.inline(de)), ""]
            for p in n.find_all(lambda x: x.tag=="p"):
                out += [self.inline(p), ""]
        elif n.tag in ("div", "section", "article", "details", "main"):
            if {"subnav", "gallery", "map", "mfoot", "period", "toc", "notes"} & set(c) or n.attrs.get("id") == "filters":
                return
            for k in n.children():
                self.block(k, out, level)

    def markdown(self):
        r = self.root
        import re as _re
        _m = _re.search(r"<title>\s*([^<—|]+?)\s*[—|]", (ROOT / "index.html").read_text(encoding="utf8"))
        _wies = _m.group(1) if _m else "Kronika"
        out = ["# %s. Historia wsi od średniowiecza do 2026 roku" % _wies, ""]
        notes = r.find(lambda n: n.tag == "div" and "notes" in n.cls())
        out += ["Kronika lokalna wsi w gminie Rzeczenica. Kopia tekstu strony, utworzona skryptem `narzedzia/eksport.py` z pliku `index.html`.", ""]
        for art in r.find_all(lambda n: n.tag == "article"):
            stamp = art.find(lambda n: n.tag == "div" and "stamp" in n.cls())
            prose = art.find(lambda n: n.tag == "div" and "prose" in n.cls())
            first = True
            for k in prose.children():
                if first and k.tag == "h2":
                    out += ["## %s · %s" % (self.inline(stamp), self.inline(k)), ""]
                    first = False
                else:
                    self.block(k, out)
        for sid in ("kalendarium", "indeks", "mapa", "deutsch"):
            sec = r.find(lambda n: n.tag == "section" and n.attrs.get("id") == sid)
            if sec:
                self.block(sec, out)
        sec = r.find(lambda n: n.tag == "section" and n.attrs.get("id") == "zrodla")
        out += ["## Źródła i opracowania", ""]
        for p in sec.children("p"):
            out += [self.inline(p), ""]
        for row in self.sources():
            out += ["%d. [%s](%s) · %s  " % (row[0], row[2], row[5], row[1]), "   %s%s" % (row[3], (" — " + row[4]) if row[4] else ""), ""]
        if notes:
            out += ["## O opracowaniu", "", self.inline(notes), ""]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"

    def sources(self):
        rows = []
        for li in self.root.find_all(lambda n: n.tag == "li" and n.attrs.get("id", "").startswith("ref-")):
            num, url = self.src[li.attrs["id"][4:]]
            a, p = li.find(lambda n: n.tag == "a"), li.find(lambda n: n.tag == "p")
            chk = p.find(lambda n: n.tag == "span" and "chk" in n.cls()) if p else None
            rows.append((num, li.attrs.get("data-type", ""), squash(a.text()).strip(),
                         self.inline(p, skip=(chk,)) if p else "", squash(chk.text()).strip() if chk else "", url))
        return sorted(rows)


def main():
    ex = Export(parse(ROOT / "index.html"))
    (ROOT / "Kronika.md").write_text(ex.markdown(), encoding="utf-8")
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["Numer", "Kategoria", "Tytuł", "Uwagi i sygnatury", "Stan sprawdzenia", "Adres"])
    for num, typ, title, desc, chk, url in ex.sources():
        w.writerow([num, typ, title, re.sub(r"\*+", "", desc), chk, url])
    (ROOT / "Zrodla.csv").write_text(buf.getvalue(), encoding="utf-8")
    print("Zapisano Kronika.md i Zrodla.csv (%d źródeł)." % len(ex.sources()))


if __name__ == "__main__":
    sys.exit(main())
