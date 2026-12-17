import json, sys, unittest, tempfile
from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from press.discover import PressError
from press.fixed import prepare
from watch import Shelf


class Fixed(unittest.TestCase):
    def setUp(self):
        self.b = json.loads((ROOT / "templates/print_v4/demo.json").read_bytes())
        self.item = self.b["chapters"][0]["items"][0]

    def test_intent(self):
        before = deepcopy(self.b)
        self.assertEqual(
            prepare(self.b)["chapters"][0]["items"][0]["layout"],
            dict(mode="reveal", cut=1),
        )
        self.assertEqual(self.b, before)
        self.item["blocks"][-1].pop("role")
        self.item["template"] = "compare"
        self.item["layout"] = {"part_titles": ["上司の机", "部下の机"]}
        self.assertEqual(
            prepare(self.b)["chapters"][0]["items"][0]["layout"]["mode"], "spread"
        )

    def test_item_only_template_and_reading_order(self):
        from press.document import document
        from press.render import render, expected_values
        from press.build import value_list, verify_object
        from xml.etree import ElementTree as ET

        del self.b["template"]
        self.item["template"] = "reversal"
        self.b["back"]["blurb"] = "会議の外で話そう。"
        before = deepcopy(self.b)
        doc = document(self.b)
        nodes = doc["ordered_nodes"]
        self.assertEqual(
            [n["kind"] for n in nodes],
            ["preface", "block", "chapter", "item", "block", "block",
             "afterword", "block", "colophon", "blurb"],
        )
        self.assertEqual(nodes[3]["template"], "reversal")
        self.assertTrue(nodes[5]["break_before"])
        self.assertEqual(doc["source_book"], before)
        self.assertEqual(self.b, before)
        groups = render(doc, lambda _: "")
        tree = ET.fromstring("<body>" + "".join(groups.values()) + "</body>")
        self.assertEqual(value_list(tree), expected_values(doc))
        self.assertEqual(value_list(tree)[-1], self.b["back"]["blurb"])

        del doc["source_book"]
        with self.assertRaisesRegex(PressError, "source_book"):
            verify_object(doc, Path("unused"))
        del self.b["back"]["colophon"]
        with self.assertRaisesRegex(PressError, "V4_SCHEMA"):
            document(self.b)

    def test_rejections(self):
        for mutation in [
            lambda i: i.update(layout={"cut": 2}),
            lambda i: i.update(title="問"),
            lambda i: i.update(title=i["blocks"][-1]["text"]),
            lambda i: i.update(template="essay"),
            lambda i: i.update(template="rank"),
            lambda i: i.update(template="visual"),
            lambda i: i.update(template="compare"),
            lambda i: i["blocks"][0].update(role="punchline"),
            lambda i: i["blocks"][0].update(text="答"),
            lambda i: i["blocks"][1].update(css="color:red"),
        ]:
            b = deepcopy(self.b)
            mutation(b["chapters"][0]["items"][0])
            with self.assertRaises(PressError):
                prepare(b)

    def test_drop_and_hold(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            books = base / "books"
            books.mkdir()
            shelf = Shelf(base / "cache", base)
            f = books / "demo.json"
            f.write_text(json.dumps(self.b))
            self.assertTrue(shelf.sync())
            self.assertFalse(shelf.sync())
            current = shelf.site / "current.json"
            before = current.read_bytes()
            manifest = json.loads(
                (shelf.site / json.loads(before)["manifest"]).read_bytes()
            )
            self.assertEqual(manifest["total"], 1)
            row = json.loads((shelf.site / manifest["shards"][0]["path"]).read_bytes())[
                0
            ]
            for kind in ["pdf", "epub", "thumb", "html"]:
                self.assertTrue((shelf.site / row[kind]).is_file())
            report = json.loads(
                next((shelf.out / "layout/demo").glob("*.json")).read_bytes()
            )
            for medium in ["a5", "phone"]:
                it = report[medium]["items"][1]
                self.assertGreater(it["candidates"], 1)
                self.assertEqual(it["score"], round(sum(it["points"]), 2))
                first, second = it["starts"]
                self.assertGreater(second, first)
                if medium == "a5":
                    self.assertEqual(first % 2, 1)
            f.write_text("{")
            with self.assertRaises(PressError):
                shelf.sync()
            self.assertEqual(before, current.read_bytes())
            f.unlink()
            with self.assertRaises(PressError):
                shelf.sync()
            self.assertEqual(before, current.read_bytes())
            self.b["version"] = "1.0.1"
            f.write_text(json.dumps(self.b))
            self.assertTrue(shelf.sync())
            self.assertNotEqual(before, current.read_bytes())
