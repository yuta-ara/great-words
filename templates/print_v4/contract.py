"""Normalize author intent in memory. Never rewrite book files."""

import json, re, copy, hashlib
from pathlib import Path
from jsonschema import Draft202012Validator

schema = Path(__file__).resolve().parents[2] / "schemas/book-v4.schema.json"
validator = Draft202012Validator(json.loads(schema.read_text()))
modes = dict(
    qa="reveal",
    reversal="reveal",
    rank="reveal",
    satire="reveal",
    story="reveal",
    compare="spread",
    visual="spread",
    essay="flow",
)
labels = set(
    "問 答 答え 問い 質問 返事 常識 非常識 本音 建前 表の声 裏の声 こちら側 向こう側 その裏 読み解く 前篇 後篇 一頁完結 解説 三流 二流 一流 Q A".split()
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def check_blocks(blocks, key):
    for i, b in enumerate(blocks):
        if b["type"] == "table":
            require(
                all(len(row) == len(b["headers"]) for row in b["rows"]),
                key + " TABLE_WIDTH",
            )
        else:
            require(b["text"].strip() not in labels, key + " BODY_LABEL")
            if b.get("speaker") in labels:
                require(
                    b["speaker"] in ("三流", "二流", "一流"), key + " SPEAKER_LABEL"
                )
        b["_key"] = key + "/" + str(i)


def normalize(book):
    error = next(validator.iter_errors(book), None)
    if error:
        raise ValueError(
            "/" + ("/".join(map(str, error.absolute_path))) + " " + str(error.validator)
        )
    require(type(book["schema_version"]) == int, "VERSION")
    b = copy.deepcopy(book)
    cover = b.setdefault("cover", {})
    cover.setdefault(
        "palette",
        ("ink", "paper", "red")[hashlib.sha256(b["id"].encode()).digest()[0] % 3],
    )
    breaks = cover.get("breaks", [])
    require(
        breaks == sorted(breaks)
        and all(type(v) == int and v < len(b["title"]) for v in breaks),
        "COVER_BREAKS",
    )
    for k, s in [("front", b["front"]["preface"]), ("back", b["back"]["afterword"])]:
        a = s["blocks"]
        check_blocks(a, k)
        require(
            "cut" not in s or type(s["cut"]) == int and s["cut"] < len(a), k + " CUT"
        )
        require(not any(v.get("role") == "punchline" for v in a), k + " PUNCHLINE")
    cols = b["back"]["colophon"]
    require(len({c["label"] for c in cols}) == len(cols), "COLOPHON")
    ids = set()
    for ch in b["chapters"]:
        require(ch["id"] not in ids, "DUPLICATE_ID")
        ids.add(ch["id"])
        for it in ch["items"]:
            key = it["id"]
            require(key not in ids, key + " DUPLICATE_ID")
            ids.add(key)
            a = it["blocks"]
            check_blocks(a, "it-" + key)
            hits = [i for i, x in enumerate(a) if x.get("role") == "punchline"]
            require(len(hits) <= 1 and hits != [0], key + " PUNCHLINE")
            t = it.setdefault(
                "template", b.get("template", "reversal" if hits else "essay")
            )
            layout = it.setdefault("layout", {})
            m = layout.setdefault("mode", modes[t])
            require(m == modes[t] or t == "essay" and m == "single", key + " MODE")
            parts = layout.get("part_titles", [])
            require(
                all(x.strip() not in labels for x in [it["title"], *parts]),
                key + " TITLE_LABEL",
            )
            if parts:
                require(parts[0] != parts[1], key + " TITLE_REPEAT")
            if hits:
                require(
                    m == "reveal" and layout.get("cut", hits[0]) == hits[0],
                    key + " CONFLICT",
                )
                layout["cut"] = hits[0]
                punch = re.sub(r"\W", "", a[hits[0]]["text"])
                require(
                    punch
                    and all(
                        punch not in re.sub(r"\W", "", v)
                        for v in [
                            b["title"],
                            ch["title"],
                            it["title"],
                            *parts[:1],
                            *(x.get("text", "") for x in a[: hits[0]]),
                        ]
                    ),
                    key + " SPOILER",
                )
            if t == "essay":
                require("cut" not in layout and not parts, key + " ESSAY")
                continue
            require(len(a) > 1, key + " TWO_PARTS")
            if t == "rank":
                ranks = [
                    (i, x["speaker"]) for i, x in enumerate(a) if x["type"] == "speech"
                ]
                require(
                    [s for _, s in ranks] == ["三流", "二流", "一流"], key + " RANK"
                )
                layout.setdefault("cut", ranks[2][0])
                require(layout["cut"] == ranks[2][0], key + " RANK_CUT")
            if t == "compare":
                require(parts, key + " PART_TITLES")
            if t == "visual":
                idx = next((i for i, x in enumerate(a) if x["type"] == "table"), None)
                require(idx is not None, key + " TABLE")
                layout.setdefault("cut", idx + 1)
                require(layout["cut"] > idx, key + " TABLE_SIDE")
            if "cut" not in layout:
                # The last paragraph is the reveal by default. Balance comparisons by length.
                weights = [len(x.get("text", "")) or len(str(x)) for x in a]
                if m == "reveal" and sum(weights[:-1]) <= 420:
                    layout["cut"] = len(a) - 1
                else:
                    total = sum(weights)
                    from itertools import accumulate

                    layout["cut"] = min(
                        enumerate(accumulate(weights[:-1]), 1),
                        key=lambda pair: abs(pair[1] * 2 - total),
                    )[0]
            require(
                type(layout["cut"]) == int and 0 < layout["cut"] < len(a), key + " CUT"
            )
    return b
