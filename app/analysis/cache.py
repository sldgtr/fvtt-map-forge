"""A bounded, thread-safe preprocessing cache; grid/geometry stages always rerun."""
import hashlib
from collections import OrderedDict
from threading import Lock

from app.analysis.models import checkpoint
from app.analysis.preprocessing import preprocess


class PreprocessCache:
    def __init__(self, max_bytes=64*1024*1024, max_entries=2):
        self.max_bytes, self.max_entries = max_bytes, max_entries
        self.entries = OrderedDict()
        self.bytes = 0
        self.lock = Lock()

    def get(self, asset, settings, region=None, cancel=None):
        checkpoint(cancel)
        digest = hashlib.sha256(asset.data).hexdigest()
        names = ("max_dimension", "sensitivity", "edge_low", "edge_high", "adaptive", "contrast", "blur", "morphology")
        key = (digest, tuple(region or (0,0,asset.width,asset.height)), tuple(getattr(settings,n) for n in names))
        with self.lock:
            if key in self.entries:
                prepared, _ = self.entries[key]
                self.entries.move_to_end(key)
                return prepared, True
        prepared = preprocess(asset, settings, region, cancel)
        arrays = (prepared.rgb, prepared.gray, prepared.edges, prepared.mask)
        size = sum(a.nbytes for a in arrays)
        for array in arrays:
            array.flags.writeable = False
        with self.lock:
            if key not in self.entries and size <= self.max_bytes:
                while self.entries and (len(self.entries) >= self.max_entries or self.bytes+size > self.max_bytes):
                    _, (_, removed) = self.entries.popitem(last=False)
                    self.bytes -= removed
                self.entries[key] = (prepared, size)
                self.bytes += size
        return prepared, False


CACHE = PreprocessCache()
