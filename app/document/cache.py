"""Local content-addressed, versioned analysis cache; no credentials are stored."""
import json
import os
import tempfile
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from app.document.models import Page, decode

ANALYSIS_VERSION = "v3.1-layout-graph"


class AnalysisCache:
    def __init__(self, root, digest, settings=None):
        key = sha256(json.dumps([digest, ANALYSIS_VERSION, settings or {}], sort_keys=True).encode()).hexdigest()
        self.directory = Path(root) / key
        self.directory.mkdir(parents=True, exist_ok=True)

    def pages(self):
        result = {}
        for path in self.directory.glob("page-*.json"):
            try:
                page = decode(Page, json.loads(path.read_text(encoding="utf-8")))
                result[page.source.page] = page
            except (ValueError, TypeError, KeyError):
                continue
        return result

    def put_page(self, page):
        target = self.directory / f"page-{page.source.page:06}.json"
        fd, name = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(asdict(page), stream, ensure_ascii=False, allow_nan=False)
            os.replace(name, target)
        finally:
            Path(name).unlink(missing_ok=True)

    def completed(self):
        from app.document.storage import load_adventure
        path = self.directory / "analysis.fvttmap"
        if path.exists():
            try:
                return load_adventure(path)
            except (ValueError, KeyError, OSError):
                pass
        return None

    def put_completed(self, bundle):
        from app.document.storage import save_adventure
        save_adventure(bundle, self.directory / "analysis.fvttmap")
