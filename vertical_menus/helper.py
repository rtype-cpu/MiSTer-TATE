"""The setup's slow counting in a program of its own, at a low priority: the menu answers at once meanwhile. It starts as a copy of the
menu (fork), works out what the menu is told to ask for next, and sends back what it found a piece at a time"""
import os, pickle, select, signal, struct, threading, time

PIECE = 200      # entries in one piece: reading a large one would hold up the menu

class Helper:
    def __init__(self, work, take, lost):
        """work(ask, send) runs in the helper: ask(wait) gives the newest the menu told, or None. take(piece) runs in the menu, in a thread,
        and so does lost() when the helper ends by itself"""
        down, self.tell_fd = os.pipe(); up, send_fd = os.pipe(); self.told = None; self.failed = False
        self.pid = os.fork()
        if not self.pid:
            try: os.close(self.tell_fd); os.close(up); self._run(work, down, send_fd)
            finally: os._exit(0)
        os.close(down); os.close(send_fd)
        threading.Thread(target=self._read, args=(up, take, lost), daemon=True).start()

    def _run(self, work, down, out):
        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT): signal.signal(s, signal.SIG_DFL)
        null = os.open(os.devnull, os.O_RDWR)
        for fd in (0, 1, 2): os.dup2(null, fd)      # the screen and the keys are the menu's
        os.nice(10)
        def ask(wait):
            new = None
            while select.select([down], [], [], None if wait and new is None else 0)[0]:
                head = os.read(down, 4)
                if not head: os._exit(0)            # the menu has ended
                new = pickle.loads(self._all(down, struct.unpack("I", head)[0]))
            return new
        def send(piece):
            d = pickle.dumps(piece, 4); d = memoryview(struct.pack("I", len(d)) + d)
            while d: d = d[os.write(out, d):]
        work(ask, send)

    @staticmethod
    def _all(fd, n):
        b = bytearray()
        while len(b) < n:
            x = os.read(fd, n - len(b))
            if not x: raise EOFError
            b += x
        return bytes(b)

    def _read(self, up, take, lost):
        try:
            while self.pid: take(pickle.loads(self._all(up, struct.unpack("I", self._all(up, 4))[0]))); time.sleep(0.01)
        except (EOFError, OSError, struct.error): pass
        os.close(up); pid, self.pid = self.pid, 0
        if pid: self.failed = True; self._end(pid); lost()

    @staticmethod
    def _end(pid):
        try: os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)
        except OSError: pass

    def tell(self, what):
        """what the menu needs now"""
        if what == self.told or not self.pid: return
        d = pickle.dumps(what, 4)
        try: os.write(self.tell_fd, struct.pack("I", len(d)) + d); self.told = what
        except OSError: pass

    def stop(self):
        pid, self.pid = self.pid, 0
        if pid: self._end(pid)
        if self.tell_fd is not None: os.close(self.tell_fd); self.tell_fd = None
