"""Adapter between the existing publishing transaction and the v4 renderer."""

import subprocess, sys, json
from .discover import ROOT, PressError, compact

TEMPLATES = ROOT / "templates" / "print_v4"
from functools import lru_cache


@lru_cache
def contract():
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location("araki_schema", TEMPLATES / "contract.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(book):
    try:
        return contract().normalize(book)
    except ValueError as e:
        raise PressError("V4_SCHEMA", detail=str(e)) from e


def job(task, book, dest):
    result = subprocess.run(
        [sys.executable, str(TEMPLATES / task), "-", str(dest)],
        input=compact(book),
        capture_output=True,
    )
    if result.returncode:
        raise PressError(
            "V4_" + task.split(".")[0].upper(),
            detail=result.stderr.decode(errors="replace").strip().split("\n")[-1][:250],
            exit_code=4,
        )
    return json.loads(result.stdout)
