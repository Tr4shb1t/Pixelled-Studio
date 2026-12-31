"""Only the inactive Pixelled package is writable through the updater."""
import os
import hashlib
import binascii

LEGACY = ("__init__", "_fast", "_ops", "_output", "_pio",
           "core", "fonts", "graphics", "matrix", "stripe")
MODULES = LEGACY + ("_native",)


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read()
    except OSError as e:
        if e.args[0] != 2:
            raise
        return default


def remove(path):
    try:
        os.remove(path)
    except OSError as e:
        if e.args[0] != 2:
            raise


def atomic(path, value):
    with open(path + ".tmp", "w") as f:
        f.write(value)
    if read(path + ".tmp") != value:
        raise OSError("write failed")
    os.rename(path + ".tmp", path)


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(512)
            if not b:
                break
            h.update(b)
    return binascii.hexlify(h.digest()).decode()


def package(slot):
    return "pl_" + slot + "/pixelled"


class Slots:
    def __init__(self):
        self.base = read("pl.active", "base")
        if self.base not in ("A", "B"):
            self.base = "base"
        self.slot = self.base
        self.pending = False
        self.manifest = None
        self.reboot = False
        trial = read("pl.trial")
        # A trial ticket is consumed BEFORE any candidate import.
        if trial in ("A", "B") and trial != self.base:
            remove("pl.trial")
            self.slot = trial
            self.pending = True
        self.target = "B" if self.base == "A" else "A"

    def begin(self, manifest):
        if self.pending or self.reboot or type(manifest) is not dict:
            raise ValueError("Update gesperrt")
        ext = ".mpy" if "__init__.mpy" in manifest else ".py"
        modules = MODULES if "_native" + ext in manifest else LEGACY
        if len(manifest) != len(modules):
            raise ValueError("Modulsatz passt nicht")
        total = 0
        for mod in modules:
            item = manifest.get(mod + ext)
            if type(item) is not list or len(item) != 2:
                raise ValueError("Modul fehlt")
            size, sha = item
            if type(size) is not int or not 1 <= size <= 49152 or type(sha) is not str or len(sha) != 64:
                raise ValueError("Manifest ungueltig")
            total += size
        if total > 160000:
            raise ValueError("Paket zu gross")
        self.manifest = None
        folder = package(self.target)
        for directory in ("pl_" + self.target, folder):
            try:
                os.mkdir(directory)
            except OSError as e:
                if e.args[0] != 17:
                    raise
        for name in os.listdir(folder):
            if name.split(".")[0] not in MODULES or name not in (
                    name.split(".")[0] + ".mpy", name.split(".")[0] + ".py"):
                raise ValueError("Fremde Datei im Zielordner")
            os.remove(folder + "/" + name)
        self.manifest = manifest

    def chunk(self, name, offset, data):
        if not self.manifest or name not in self.manifest or not 0 < len(data) <= 3072:
            raise ValueError("Block ungueltig")
        path = package(self.target) + "/" + name
        if offset < 0 or offset + len(data) > self.manifest[name][0]:
            raise ValueError("Block zu gross")
        if offset and os.stat(path)[6] != offset:
            raise ValueError("Reihenfolge")
        with open(path, "ab" if offset else "wb") as f:
            if f.write(data) != len(data):
                raise OSError("Flash voll")

    def launch(self):
        if not self.manifest or self.pending:
            raise ValueError("Kein Update")
        for name in self.manifest:
            path = package(self.target) + "/" + name
            size, sha = self.manifest[name]
            if os.stat(path)[6] != size or digest(path) != sha:
                raise ValueError("Pruefsumme " + name)
        self.manifest = None
        atomic("pl.trial", self.target)
        self.reboot = True

    def confirm(self):
        if not self.pending or self.reboot:
            raise ValueError("Kein Testlauf")
        atomic("pl.active", self.slot)
        self.base = self.slot
        self.target = "B" if self.base == "A" else "A"
        self.pending = False

    def fallback(self):
        if not self.pending:
            atomic("pl.active", "base")
        remove("pl.trial")
        self.reboot = True
