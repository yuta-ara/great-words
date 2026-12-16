"""Exercise every template and all actual manuscripts without publishing output."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from html import escape
import argparse
import json
from template_catalog import load_registry, read_books, validate_book, render_catalog
from export_books import export

def fixture(key, definition):
    keys = {field for side in ("left","right") for field,_ in definition[side]}
    return {"id":"fixture-"+key.replace("_","-"),"schema_version":2,"title":"見本の本",
            "author":"荒木書店","subtitle":"表示の確認","template":key,
            "chapters":[{"id":1,"title":"第一章"}],
            "items":[{"id":1,"chapter":1,"theme":"見出し",
                       **{field:"本文 "+field+" < & >" for field in keys}}]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf",action="store_true")
    args = parser.parse_args()
    registry = load_registry()
    assert len(registry["templates"]) >= 31
    samples = Path(__file__).resolve().parents[1] / "templates" / "samples"
    assert {p.stem for p in samples.glob("*.json")} == set(registry["templates"])
    for key, definition in registry["templates"].items():
        sample = json.loads((samples / f"{key}.json").read_text(encoding="utf-8"))
        assert sample["template"] == key
        assert validate_book(sample, registry) == key
        assert len(sample["chapters"]) == len(sample["items"]) == 2
        for item in sample["items"]:
            assert all(isinstance(item.get(field), str) and item[field].strip()
                       for side in ("left", "right") for field, _ in definition[side])
    books = list(read_books(registry))
    generated = render_catalog(registry, books)
    assert generated.count('"url":"books/') == len(books)
    formats = {"html","epub","pdf"} if args.pdf else {"html","epub"}
    with TemporaryDirectory() as temp:
        dest = Path(temp)
        for key, definition in registry["templates"].items():
            book = fixture(key,definition)
            assert validate_book(book,registry) == key
            outputs = export(book,key,registry,dest,formats)
            html = Path(outputs["outputs"]["html"]).read_text(encoding="utf-8")
            for side in ("left","right"):
                for field,_ in definition[side]:
                    assert escape(book["items"][0][field]) in html, (key,field)
            with ZipFile(outputs["outputs"]["epub"]) as z:
                assert z.testzip() is None
                assert z.read("mimetype") == b"application/epub+zip"
                for file in z.namelist():
                    if file.endswith((".xhtml",".opf",".xml")):
                        ET.fromstring(z.read(file))
            if args.pdf:
                assert outputs["pdf_pages"] >= 4
            sample = json.loads((samples / f"{key}.json").read_text(encoding="utf-8"))
            sample_output = export(sample, key, registry, dest, {"html","epub"})
            sample_html = Path(sample_output["outputs"]["html"]).read_text(encoding="utf-8")
            for item in sample["items"]:
                for side in ("left","right"):
                    for field, _ in definition[side]:
                        assert escape(item[field]) in sample_html, (key, field)
        for book,key in books:
            outputs=export(book,key,registry,dest,{"html","epub"})
            assert outputs["items"] == len(book["items"])
        try:
            bad=fixture("tier",registry["templates"]["tier"])
            del bad["items"][0]["first"]
            validate_book(bad,registry)
        except ValueError:
            pass
        else:
            raise AssertionError("Incomplete comparison unexpectedly accepted")
        print(f"{len(registry['templates'])} template fixtures, {len(books)} manuscripts: passed")

if __name__=="__main__":
    main()
