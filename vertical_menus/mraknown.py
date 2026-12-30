"""What Install works out from the text of the MRAs, kept between Installs: which of its changes an MRA has a place for, and its names.
An answer counts while the MRA has the same size and date, and while the code that gives it (mracopy.py and this file) is the same; else
the MRA is read again. Whatever else decides about a game (ROMs, cores, settings, saves, MiSTer.ini) is not in here: Install looks at it
each time."""
import hashlib, json, os, re
import mracopy

HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, "mra_known.json")
MOST = 40       # answers kept for one MRA: more than that, and only the ones this run used stay

def _digest(data): return hashlib.md5(data).hexdigest()
def _code():
    h = hashlib.md5()
    for f in (mracopy.__file__, __file__):
        with open(f, "rb") as x: h.update(x.read())
    return h.hexdigest()

class Known:
    """mra_known.json: {"v": the code, "mras": {path: [size, date, {question: answer}]}, "copies": {our copy: [its MRA, size, date,
    changes, the copy's size and date]}, "list": [what is in it, the file]}"""
    def __init__(self, read): self.read = read; self.data = None; self.now = {}; self.used = {}; self.dirty = False      # read: the text of an MRA
    def load(self):
        if self.data is None:
            try:
                with open(FILE, encoding="utf-8") as f: d = json.load(f)
                if d["v"] != _code() or not all(isinstance(d[k], dict) for k in ("mras", "copies")): raise ValueError
            except (OSError, ValueError, KeyError, TypeError): d = {"v": _code(), "mras": {}, "copies": {}, "list": None}
            self.data = d
        return self.data
    def share(self, games):
        """how much of a list of that many games is remembered: 0 to 1"""
        return min(1.0, len(self.load()["mras"]) / games) if games else 0.0
    def of(self, src):
        """the answers about this MRA. The first time in a run its size and date are compared; OSError when it can't be read"""
        e = self.now.get(src)
        if e is None:
            st = os.stat(src); e = self.load()["mras"].get(src)
            if not (isinstance(e, list) and len(e) == 3 and e[:2] == [st.st_size, int(st.st_mtime)] and isinstance(e[2], dict)):
                self.read(src); e = self.data["mras"][src] = [st.st_size, int(st.st_mtime), {}]; self.dirty = True
            self.now[src] = e
        return e[2]
    def ask(self, src, question, work):
        d = self.of(src); self.used.setdefault(src, set()).add(question)
        if question not in d: d[question] = work(); self.dirty = True
        return d[question]
    def same_copy(self, dst, text):
        """our copy dst is still the one made from this MRA with these changes: nothing to read or write"""
        c = self.load()["copies"].get(dst)
        try: return bool(c) and c == self._copy(dst, text)
        except OSError: return False
    def _copy(self, dst, text):
        self.of(text.src); st = os.lstat(dst); return [text.src, *self.now[text.src][:2], text.key, st.st_size, int(st.st_mtime)]
    def made(self, dst, text):
        try: self.load()["copies"][dst] = self._copy(dst, text); self.dirty = True
        except OSError: pass
    def same_list(self, parts, path):
        """TATE Arcade's list holds these parts already, and the file is as it was written"""
        try: return self.load().get("list") == [_parts(parts), _file(path)]
        except OSError: return False
    def list_made(self, parts, path): self.load()["list"] = [_parts(parts), _file(path)]; self.dirty = True
    def save(self, write):
        if not self.dirty: return
        d = self.data; d["mras"] = {p: e for p, e in d["mras"].items() if p in self.now or os.path.exists(p)}
        d["copies"] = {p: c for p, c in d["copies"].items() if os.path.lexists(p)}
        for p, e in d["mras"].items():
            if len(e[2]) > MOST: e[2] = {q: a for q, a in e[2].items() if q in self.used.get(p, ())}
        try: write(FILE, json.dumps(d, separators=(",", ":"))); self.dirty = False
        except OSError: pass        # full or read-only: the next Install works it out again
    def forget(self):
        self.__init__(self.read)
        if os.path.exists(FILE): os.remove(FILE)

def _parts(parts): return _digest("".join(f"{n}:{len(b)}:{_digest(b)}\n" for n, b in sorted(parts.items())).encode())
def _file(p):
    with open(p, "rb") as f: return _digest(f.read())

class Text:
    """an MRA with changes (mracopy.make's arguments), made only when somebody needs the text itself"""
    def __init__(self, known, src, **changes):
        self.known = known; self.src = src; self.changes = {k: v for k, v in changes.items() if v}
        self.key = _digest(json.dumps(sorted(self.changes.items())).encode())[:12] if self.changes else ""; self._text = False
    def text(self):
        """None: the MRA has no place for one of the changes"""
        if self._text is False: self._text = mracopy.make(self.known.read(self.src), **self.changes) if self.changes else self.known.read(self.src)
        return self._text
    def plus(self, **more): return Text(self.known, self.src, **{**self.changes, **more})
    def fits(self): return not self.changes or self.known.ask(self.src, "fits " + self.key, lambda: self.text() is not None)
    def alters(self, **more):
        """do these changes change anything in this text?"""
        new = self.plus(**more); return self.known.ask(self.src, f"alters {self.key} {new.key}", lambda: new.text() != self.text())
    def tag(self, name): return self.known.ask(self.src, f"{name} {self.key}", lambda: mracopy.mra_tag(self.text(), name))
    def dips(self):
        """the default of its switches, None without one"""
        def look(): m = re.search(r'<switches\b[^>]*\bdefault="([^"]*)"', mracopy.nocom(self.text())); return m and m.group(1)
        return self.known.ask(self.src, "dips " + self.key, look)
