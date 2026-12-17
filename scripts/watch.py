"""Continuously rebuild a private, loopback-only reading shelf on JSON drops."""

import argparse, functools, fcntl, json, os, shutil, sys, time, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from press.discover import ROOT, read, paths, sha, PressError
from press.build import build_one, write_json, FILES
from press.catalog import make_catalog
from publish import outdir


class Shelf:
    def __init__(self, cache, root=ROOT):
        self.root = root
        self.out = cache / "build"
        self.site = cache / "site"
        self.site.mkdir(parents=True, exist_ok=True)
        self.signature = {}
        self.records = {}
        self.code = tuple((p, p.stat().st_mtime_ns) for p in self.code_paths())
        if not (self.site / "current.json").exists():
            self.install([])

    def code_paths(self):
        return sorted(
            p
            for d in ["scripts/press", "templates/print_v4", "web", "schemas"]
            for p in (ROOT / d).glob("*")
            if p.is_file()
        )

    def install(self, records):
        for filename in ("index.html", "shelf.js", "shelf.css"):
            dest = self.site / filename
            tmp = dest.with_suffix(".tmp")
            shutil.copyfile(ROOT / "web" / filename, tmp)
            os.replace(tmp, dest)
        current = make_catalog(records, self.site)
        write_json(self.site / "current.json", current)

    def sync(self):
        if self.code != tuple((p, p.stat().st_mtime_ns) for p in self.code_paths()):
            raise SystemExit("組版プログラムが更新されました。再起動してください。")

        def snapshot():
            result = {}
            for p in paths(self.root):
                stat = p.stat()
                result[p] = (
                    stat.st_mtime_ns,
                    stat.st_size,
                    stat.st_ino,
                    stat.st_ctime_ns,
                )
            return result

        sig = snapshot()
        # Never silently withdraw a title on a transient delete or failed edit.
        if not self.signature and (self.site / "current.json").exists():
            current = json.loads((self.site / "current.json").read_bytes())
            manifest = json.loads((self.site / current["manifest"]).read_bytes())
            previous = {
                r["id"]
                for s in manifest["shards"]
                for r in json.loads((self.site / s["path"]).read_bytes())
            }
        else:
            previous = {p.stem for p in self.signature}
        missing = previous - {p.stem for p in sig}
        if missing:
            raise PressError("REMOVAL_HELD", detail=",".join(sorted(missing)))
        if sig == self.signature:
            return False
        records = dict(self.records)
        for p, stat in sig.items():
            if self.signature.get(p) == stat:
                continue
            record, _ = build_one(p, self.out, True)
            if sha(read(p)[1]) != record["input_sha256"]:
                raise PressError("STALE_INPUT", detail=p.stem)
            record["rank"] = [1, 0, p.stem]
            records[p] = record
            relative = Path("objects") / p.stem / record["key"]
            folder = self.site / relative
            folder.mkdir(parents=True, exist_ok=True)
            for f in FILES:
                target = folder / f
                if (
                    target.exists()
                    and sha(target.read_bytes()) == record["output_hashes"][f]
                ):
                    continue
                tmp = target.with_suffix(".partial")
                shutil.copyfile(self.out / relative / f, tmp)
                if sha(tmp.read_bytes()) != record["output_hashes"][f]:
                    raise PressError("OUTPUT_HASH")
                os.replace(tmp, target)
        if snapshot() != sig:
            raise PressError("STALE_INPUT")
        self.install(list(records.values()))
        self.signature = sig
        self.records = records
        return True


class Local(SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(404)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", default=str(Path.home() / ".cache" / "araki-shelf"))
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    cache = outdir(args.cache)
    cache.mkdir(exist_ok=True, parents=True, mode=0o700)
    with (cache / "watch.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        shelf = Shelf(cache)
        if args.once:
            shelf.sync()
            print(shelf.site)
            return
        server = ThreadingHTTPServer(
            ("127.0.0.1", args.port),
            functools.partial(Local, directory=str(shelf.site)),
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("http://127.0.0.1:" + str(server.server_port) + "/", flush=True)
        delay = 2
        while True:
            try:
                if shelf.sync():
                    print(len(shelf.records), "冊を反映", flush=True)
                delay = 2
            except Exception as e:
                print("直前の本棚を維持", e, file=sys.stderr, flush=True)
                delay = min(30, delay * 2)
            time.sleep(delay)


if __name__ == "__main__":
    main()
