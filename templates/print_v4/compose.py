"""Measured line boxes shared by PDF, Web and fixed-layout EPUB."""

from contract import require, labels
from functools import lru_cache
from dataclasses import dataclass, field
from itertools import product
from math import ceil
import re

A5 = (148 * 72 / 25.4, 210 * 72 / 25.4)
PHONE = (234, 404)
K = "#24211e"
R = "#a63424"
G = "#726860"
C = "#f6f0e3"
INK = "#152f38"
L = "#d8cdbb"
END = "、。，．！？）」』】〉》〕］ぁぃぅぇぉっゃゅょー…％：；!?,.%"
OPEN = "「『（【〈《〔［"
# measure, measure width inset, paragraph space, heading size delta
STYLES = [(16, 0, 4, -1), (17.5, 8, 7, 0), (19, 18, 10, 1), (18, 26, 9, 0)]
TITLES = {
    "qa": ("B", 17),
    "rank": ("D", 15),
    "satire": ("B", 17),
    "reversal": ("D", 16),
    "story": ("B", 18),
    "visual": ("D", 15),
    "compare": ("D", 16),
    "essay": ("B", 16),
}


@dataclass
class Page:
    anchor: str
    ops: list = field(default_factory=list)
    links: list = field(default_factory=list)

    def rect(self, x, y, w, h, color):
        self.ops.append(["r", x, y, w, h, color])

    def text(self, x, y, s, size=10, font="M", color=K, key=""):
        self.ops.append(["t", x, y, s, size, font, color, key])


class Composer:
    def __init__(self, b, fonts, phone=False):
        self.b = b
        self.fonts = fonts
        self.phone = phone
        self.w, self.h = PHONE if phone else A5
        self.margin = 18 if phone else 49
        self.u = self.w - 2 * self.margin
        self.pages = []
        self.toc = []
        self.report = []
        self.history = []
        self.top = 50 if phone else 86
        self.bottom = self.h - (30 if phone else 60)
        self.fs = 10.2 if phone else 10

    @lru_cache(maxsize=32000)
    def width(self, s, font="M"):
        f = self.fonts[font]
        require(all(f.has_glyph(ord(c)) for c in s), "GLYPH " + s[:20])
        return f.text_length(s, fontsize=1)

    def lines(self, s, width, size, font="M", balance=False):
        def legal(i):
            return i == len(s) or (
                s[i] not in END
                and s[i - 1] not in OPEN
                and not all(c.isascii() and c.isalnum() for c in s[i - 1 : i + 1])
            )

        limit = width / size

        def run(cap):
            start = 0
            rows = []
            while start < len(s):
                i = start
                used = 0
                last = start
                while i < len(s) and used + self.width(s[i], font) <= cap + 0.00001:
                    used += self.width(s[i], font)
                    i += 1
                    if legal(i):
                        last = i
                if last == start:
                    return []
                rows.append(s[start:last])
                start = last
            return rows

        rows = run(limit)
        require(rows, "UNBREAKABLE " + s[:24])
        if balance and len(rows) > 1:
            for i in range(11):
                trial = run(min(limit, self.width(s, font) / len(rows) + i * 0.5))
                if len(trial) == len(rows):
                    return trial
        return rows

    def new(self, anchor, title=None, level=1):
        p = Page(anchor)
        self.pages.append(p)
        if title:
            self.toc.append([level, title, len(self.pages)])
        return p

    def left(self):
        return (
            self.margin
            if self.phone
            else self.margin + (6 if len(self.pages) % 2 else -6)
        )

    def center(self, p, s, y, sz, font="B", color=K):
        p.text((self.w - self.width(s, font) * sz) / 2, y, s, sz, font, color)

    def running(self, p, heading):
        x = self.left()
        sz = 7 if self.phone else 8
        if self.width(heading, "S") * sz > self.u:
            heading = self.b["title"]
        if self.width(heading, "S") * sz <= self.u:
            p.text(x, self.top * 0.46, heading, sz, "S", G)
        n = str(len(self.pages))
        right = len(self.pages) % 2 == 1 or self.phone
        p.text(
            x + self.u - self.width(n, "S") * 8 if right else x,
            self.h - (12 if self.phone else 28),
            n,
            8,
            "S",
            G,
        )

    def table(self, b, width):
        key = b["_key"]
        col = width / len(b["headers"])
        y = 0
        ops = Page("")
        for s in self.lines(b["caption"], width, 10, "B"):
            ops.text(0, y, s, 10, "B", K, key)
            y += 16
        ops.rect(0, y - 4, width, 1, R)
        for i, row in enumerate([b["headers"]] + b["rows"]):
            font = "D" if not i else "M"
            fs = 9 if self.phone else 9.5
            cells = [self.lines(s, col - 7, fs, font) for s in row]
            for j, cell in enumerate(cells):
                for k, s in enumerate(cell):
                    ops.text(
                        j * col + 3,
                        y + 12 + k * 14,
                        s,
                        fs,
                        font,
                        R if not i else K,
                        key + "/" + str(i) + "/" + str(j),
                    )
            y += 10 + 14 * max(map(len, cells))
            ops.rect(0, y - 4, width, 0.55, L)
        return ops.ops, y

    def arrange(self, t, heading, blocks, style, side, allow_flow):
        step, inset, gap, delta = STYLES[style]
        if self.phone:
            inset *= 0.4
            gap *= 0.8
            step -= 0.5
        width = self.u - inset * 2
        face, sz = TITLES[t]
        if side and t == "reversal":
            face = "B"
        sz += delta - (2 if self.phone else 0)
        if self.width(heading, face) * sz > width * 1.8:
            sz -= 2
        pages = [Page("")]
        y = 0
        short = 0
        heads = 0
        if heading:
            rows = self.lines(heading, width, sz, face, True)
            heads = len(rows)
            for line in rows:
                pages[0].text(inset, y, line, sz, face)
                y += sz * 1.42
            if t in ("compare", "satire", "visual"):
                pages[0].rect(inset, y - 10, width, 0.85, R if t != "satire" else L)
            y += 10 if self.phone else 17

        def advance():
            nonlocal y
            require(
                allow_flow and any(o[0] == "t" and o[-1] for o in pages[-1].ops),
                "OVERFLOW",
            )
            pages.append(Page(""))
            y = 0

        height = self.bottom - self.top
        for idx, b in enumerate(blocks):
            if b["type"] == "table":
                ops, th = self.table(b, width)
                if y + th > height:
                    advance()
                require(th <= height, "TABLE_OVERFLOW")
                for op in ops:
                    op[1] += inset
                    op[2] += y
                    pages[-1].ops.append(op)
                y += th + gap + 10
                continue
            role = b.get("role")
            strong = bool(role) or b["type"] == "speech"
            font = "B" if strong else "M"
            size = (
                (14 if self.phone else 16)
                if role == "punchline"
                else 12.5 if strong else self.fs
            )
            lead = max(step, size * 1.58)
            s = b["text"]
            if b["type"] == "speech" and b["speaker"] not in labels:
                s = b["speaker"] + "　" + s
            if not strong and not s.startswith(("「", "『")):
                s = "　" + s
            rows = self.lines(s, width, size, font, strong)
            short += int(len(rows) > 1 and self.width(rows[-1], font) < 3)
            if (
                strong
                and len(rows) * lead <= height
                and y + (len(rows) - 1) * lead > height
            ):
                advance()
            j = 0
            while j < len(rows):
                cap = int((height - y) // lead) + 1
                if cap <= 0 or cap == 1 and len(rows) - j > 1:
                    advance()
                    continue
                take = min(cap, len(rows) - j)
                if len(rows) - j - take == 1 and take > 2:
                    take -= 1
                for line in rows[j : j + take]:
                    pages[-1].text(
                        inset,
                        y,
                        line,
                        size,
                        font,
                        R if role == "emphasis" else K,
                        b["_key"],
                    )
                    y += lead
                j += take
                if j < len(rows):
                    advance()
            if strong:
                y += gap + 5
            y += gap
        # Optical centre is slightly above the geometric centre.
        spans = [max(op[2] for op in p.ops) for p in pages]
        shifts = [
            (
                max(0, (height - v) * (0.36 if style != 3 else 0.46))
                if len(pages) == 1
                else 0
            )
            for v in spans
        ]
        return dict(
            pages=pages,
            shifts=shifts,
            span=spans[-1],
            short=short,
            heads=heads,
            style=style,
            step=step,
        )

    def grade(self, parts, m):
        h = self.bottom - self.top
        a = parts[0]
        styles = tuple(p["style"] for p in parts)
        read = max(
            0,
            25
            - sum(2 * p["short"] + abs(17.5 - p["step"]) for p in parts) / len(parts),
        )
        space = max(
            0,
            20
            - sum(
                abs((h - p["span"] - 2 * p["shifts"][0]) / h - 0.13) * 16 for p in parts
            )
            / len(parts),
        )
        turn = max(
            0,
            20
            - sum(
                3 * (len(p["pages"]) - 1)
                + 6 * (len(p["pages"]) > 1 and p["span"] < h * 0.15)
                for p in parts
            ),
        )
        focus = max(0, 15 - sum(3 * max(0, p["heads"] - 1) for p in parts))
        balance = 10
        if m == "spread":
            balance = max(
                0,
                10
                - 12 * abs(a["span"] - parts[1]["span"]) / h
                - 3 * abs(a["heads"] - parts[1]["heads"]),
            )
        elif m == "reveal":
            balance -= max(0, (parts[1]["span"] - a["span"]) / h * 4)
        rhythm = (
            10
            - (4 if self.history and styles == self.history[-1] else 0)
            - (2 if styles in self.history[-3:-1] else 0)
        )
        return [round(x, 2) for x in (read, space, turn, focus, balance, rhythm)]

    def add_item(self, it, chapter, section=False):
        t = it["template"]
        layout = it["layout"]
        m = layout["mode"]
        cut = layout.get("cut")
        a = it["blocks"]
        groups = [a] if not cut else [a[:cut], a[cut:]]
        titles = layout.get("part_titles", [it["title"], ""])
        key = it["id"] if section else "it-" + it["id"]
        choices = []
        for side, group in enumerate(groups):
            options = []
            for style in range(len(STYLES)):
                try:
                    opts = self.arrange(
                        t, titles[side], group, style, side, self.phone or m == "flow"
                    )
                    options.append(opts)
                except ValueError as e:
                    why = str(e)
            if not options:
                raise ValueError(key + " " + why)
            choices.append(options)
        trials = []
        for parts in product(*choices):
            if m == "spread" and not self.phone:
                if parts[0]["style"] != parts[1]["style"]:
                    continue
                for v in parts:
                    v["shifts"][0] = min(x["shifts"][0] for x in parts)
            points = self.grade(parts, m)
            trials.append((round(sum(points), 2), points, parts))
        require(trials, key + " NO_PAIR")
        score, points, parts = max(trials, key=lambda r: r[0])
        styles = tuple(v["style"] for v in parts)
        self.history.append(styles)
        if (
            not self.phone
            and m in ("reveal", "spread")
            and (len(self.pages) + 1) % 2 != int(m == "reveal")
        ):
            # A physical leaf separates the preceding story from this spread.
            pad = self.new("leaf-" + key)
            self.mark(pad)
        starts = []
        for side, part in enumerate(parts):
            starts.append(len(self.pages) + 1)
            for k, draft in enumerate(part["pages"]):
                p = self.new(
                    key + ":" + str(side) + ":" + str(k),
                    it["title"] if not k and not side else None,
                    1 if section else 2,
                )
                self.running(p, chapter if not side else it["title"])
                for op in draft.ops:
                    op[1] += self.left()
                    op[2] += self.top + part["shifts"][k]
                    p.ops.append(op)
        self.report.append(
            dict(
                id=key,
                mode=m,
                starts=starts,
                variants=styles,
                score=score,
                points=points,
                candidates=len(trials),
            )
        )

    def mark(self, p, fg=K, accent=R, y=None):
        d = self.w * 0.017
        for i in range(5):
            p.rect(
                self.w / 2 + (i - 2.35) * d * 1.55,
                (y or self.h * 0.5) - (d * 0.7 if i == 3 else 0),
                d,
                d,
                accent if i == 3 else fg,
            )

    def cover(self, back=False):
        b = self.b
        bg, fg = {"ink": (INK, C), "paper": (C, K), "red": (R, C)}[
            b["cover"]["palette"]
        ]
        p = self.new("end" if back else "cover", "裏表紙" if back else "表紙")
        p.rect(0, 0, self.w, self.h, bg)
        w = self.w * 0.8
        x = self.w * 0.1
        if back:
            for i, line in enumerate(
                self.lines(
                    b["back"].get("blurb", b["title"]), w, self.w * 0.045, "B", True
                )
            ):
                p.text(x, self.h * (0.32 + 0.052 * i), line, self.w * 0.045, "B", fg)
            self.mark(p, fg, INK if bg == R else R, self.h * 0.88)
            return
        byline = min(self.w * 0.03, w / self.width(b["author"], "D"))
        require(byline >= self.w * 0.02, "AUTHOR_WIDTH")
        p.text(x, self.h * 0.097, b["author"], byline, "D", fg)
        p.rect(x, self.h * 0.135, w, 0.8, fg)
        title = b["title"]
        cuts = b["cover"].get("breaks", [])
        for size in range(int(self.w * 0.17), int(self.w * 0.042), -1):
            if cuts:
                rows = [title[i:j] for i, j in zip([0] + cuts, cuts + [len(title)])]
                if max(self.width(s, "B") for s in rows) * size > w:
                    continue
            else:
                try:
                    rows = self.lines(title, w, size, "B", True)
                except ValueError:
                    continue
            if len(rows) <= 4 and len(rows) * size * 1.22 < self.h * 0.51:
                break
        else:
            raise ValueError("COVER_TITLE")
        for i, row in enumerate(rows):
            p.text(x, self.h * 0.215 + size * (0.95 + i * 1.22), row, size, "B", fg)
        for i, s in enumerate(
            self.lines(b.get("subtitle", ""), w, self.w * 0.029, "S", True)
            if b.get("subtitle")
            else []
        ):
            require(i < 3, "SUBTITLE")
            p.text(x, self.h * (0.76 + i * 0.037), s, self.w * 0.029, "S", fg)
        self.mark(p, fg, INK if bg == R else R, self.h * 0.91)

    def section(self, key, s):
        self.add_item(
            dict(
                id=key,
                title=s["title"],
                blocks=s["blocks"],
                template="essay",
                layout={"mode": "flow", "cut": s.get("cut")},
            ),
            self.b["title"],
            True,
        )

    def compose(self):
        b = self.b
        self.cover()
        if not self.phone:
            p = self.new("fly")
            p.rect(0, 0, self.w, self.h, C)
            self.mark(p, y=self.h * 0.8)
            p = self.new("title", "扉")
            for i, s in enumerate(self.lines(b["title"], self.u, 21, "B", True)):
                self.center(p, s, 241 + i * 32, 21)
            self.center(p, b["author"], 500, 11, "D")
        self.section("preface", b["front"]["preface"])
        expected = [b["front"]["preface"]["title"]]
        for ch in b["chapters"]:
            expected.extend([ch["title"]] + [it["title"] for it in ch["items"]])
        expected.append(b["back"]["afterword"]["title"])
        # Reserve exact contents pages before resolving the destinations.
        contents = []
        y = self.h
        for i, s in enumerate(expected):
            lines = self.lines(s, self.u - 42, 10, "M", True)
            if y + len(lines) * 15 > self.bottom:
                p = self.new("toc-" + str(i), "目次" if not i else None)
                x = self.left()
                p.text(x, self.top, "目　次", 15, "B", R)
                y = self.top + 38
            contents.append((p, x, y, lines))
            y += len(lines) * 15 + (11 if self.phone else 17)
        for j, ch in enumerate(b["chapters"], 1):
            first = ch["items"][0]
            mode = first["layout"]["mode"]
            # Fold a chapter opener into the first page when a separate leaf would
            # force a blank. Reserve the full measured title and lead before scoring.
            if (
                not self.phone
                and mode in ("reveal", "spread")
                and (len(self.pages) + 1) % 2 == int(mode == "reveal")
            ):
                title = f"{j:02d}　" + ch["title"]
                lines = self.lines(title, self.u, 14, "D", True)
                lead = self.lines(ch["lead"], self.u, 10) if ch.get("lead") else []
                y = 65 + 22 * len(lines) + 16 * len(lead)
                save = self.top
                self.top = y + 33
                idx = len(self.pages)
                try:
                    self.add_item(first, ch["title"])
                except ValueError:
                    if len(self.pages) != idx:
                        raise
                else:
                    self.top = save
                    p = self.pages[idx]
                    x = self.margin + (6 if (idx + 1) % 2 else -6)
                    p.ops = [
                        op
                        for op in p.ops
                        if not (
                            op[0] == "t" and op[2] < y and op[4] == 8 and op[5] == "S"
                        )
                    ]
                    head = Page("")
                    for i, v in enumerate(lines):
                        head.text(x, 55 + i * 22, v, 14, "D", R)
                    for i, v in enumerate(lead):
                        head.text(x, 62 + len(lines) * 22 + i * 16, v, 10)
                    head.rect(x, y, self.u, 0.75, R)
                    p.ops = head.ops + p.ops
                    self.toc.insert(-1, [1, ch["title"], idx + 1])
                    for it in ch["items"][1:]:
                        self.add_item(it, ch["title"])
                    continue
                finally:
                    self.top = save
            p = self.new("ch-" + ch["id"], ch["title"])
            x = self.left()
            p.rect(0, 0, self.w, self.h, C)
            p.text(x, self.h * 0.22, str(j).zfill(2), self.w * 0.135, "B", R)
            p.rect(x, self.h * 0.30, self.u, 0.65, R)
            y = self.h * 0.45
            size = 15 if self.phone else 20
            for s in self.lines(ch["title"], self.u, size, "B", True):
                p.text(x, y, s, size, "B")
                y += size * 1.56
            if ch.get("lead"):
                y += 22
                for s in self.lines(ch["lead"], self.u, 10):
                    p.text(x, y, s, 10)
                    y += 17
            for it in ch["items"]:
                self.add_item(it, ch["title"])
        self.section("afterword", b["back"]["afterword"])
        targets = [
            e
            for e in self.toc
            if self.pages[e[2] - 1].anchor.startswith(
                ("preface:0:", "ch-", "it-", "afterword:0:")
            )
        ]
        require([x[1] for x in targets] == expected, "TOC")
        for (p, x, y, lines), (level, s, n) in zip(contents, targets):
            for i, row in enumerate(lines):
                p.text(
                    x + (8 if level == 2 else 0),
                    y + 15 * i,
                    row,
                    10,
                    "M",
                    R if level == 1 else K,
                )
            p.text(x + self.u - 9 * self.width(str(n), "S"), y, str(n), 9, "S", G)
            p.links.append([x, y - 13, self.u, 15 * len(lines) + 6, n])
        p = self.new("colophon", "奥付")
        x = self.left()
        y = self.h * 0.26
        for s in self.lines(b["title"], self.u, 15, "B", True):
            p.text(x, y, s, 15, "B")
            y += 22
        y += 17
        p.rect(x, y - 10, self.u, 0.7, R)
        for row in b["back"]["colophon"]:
            for text, face in [(row["label"], "D"), (row["text"], "M")]:
                for line in self.lines(text, self.u, 9, face):
                    p.text(x, y + 7, line, 9, face)
                    y += 14
            y += 9
        if not self.phone and len(self.pages) % 2 == 0:
            self.mark(self.new("endleaf"))
        self.cover(True)
        for n, p in enumerate(self.pages, 1):
            lines = []
            for op in p.ops:
                if op[0] == "r":
                    _, x, y, w, h, _ = op
                    bottom = y + h
                else:
                    _, x, y, s, sz, f, _, _ = op
                    w = self.width(s, f) * sz
                    bottom = y + sz * 0.18
                    require(y >= sz * 0.87, "TOP " + str(n))
                    for ax, ay, bx, by in lines:
                        require(
                            x + w <= ax + 0.1
                            or x >= bx - 0.1
                            or y + sz * 0.12 <= ay
                            or y - sz * 0.87 >= by,
                            "OVERLAP " + p.anchor,
                        )
                    lines.append((x, y - sz * 0.87, x + w, y + sz * 0.12))
                require(
                    x >= -0.001
                    and y >= 0
                    and x + w <= self.w + 0.01
                    and bottom <= self.h + 0.01,
                    "BOUNDS " + str(n) + " " + p.anchor,
                )
        return self
