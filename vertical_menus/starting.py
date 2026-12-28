"""The setup's start, ended from outside: used by ui.py while it loads the rest, and by setup_menu.py"""
import os, signal, time

HERE = os.path.dirname(os.path.abspath(__file__))
MARK, PIDF = os.path.join(HERE, ".updated"), os.path.join(HERE, ".ui.pid")
def mark_aside():
    """a start that is ended from outside (a second copy, a closed connection) before the menu came up isn't a new version that fails, but
    the launcher would take it for one: the rollback marker is put aside, main() puts it back. After two minutes it is one that hangs"""
    age = lambda p: time.time() - os.path.getmtime(p) if os.path.exists(p) else 1e9
    try:
        if min(age(MARK), age(PIDF)) < 120: os.replace(MARK, MARK + ".stopped")
    except OSError: pass
def ended(sig, frame): mark_aside(); os._exit(128 + sig)
def watch(): signal.signal(signal.SIGTERM, ended); signal.signal(signal.SIGHUP, ended)
