#!/bin/bash
# MiSTer-TATE: vertical game menus for a rotated arcade CRT (MiSTer Scripts menu).
# Install: copy this one file to /media/fat/Scripts and run it from the Scripts menu. The first run
# downloads the script and the game data from GitHub (updates.json on the main branch names the
# latest of each, with its sha256) into Scripts/vertical_menus/, then opens the menu. The modified
# cores are downloaded at Install, only when "Modified core files" is ticked. Later runs check
# for a newer script or game data at start (a few seconds at most; Options, Updates and status turns it off).
# If an updated script fails to start, the previous one is put back.
# "rt-tate-setup.sh arcade off" (or on) works over SSH, with no screen: MiSTer's menu back, or TATE Arcade.
# Text-only menu: VM_PLAIN=1. Command line: python3 vertical_menus/vm.py help
REPO="rtype-cpu/MiSTer-TATE"
UPDATES="${VM_UPDATES_URL:-https://raw.githubusercontent.com/$REPO/main/updates.json}"
SCRIPTS="$(dirname "$(readlink -f "$0")")"
DIR="$SCRIPTS/vertical_menus"

if [ "$1" = arcade ]; then
    [ -f "$DIR/vm.py" ] || { echo "MiSTer-TATE is not installed"; exit 1; }
    exec python3 "$DIR/vm.py" "$@"
fi

if [ ! -f "$DIR/ui.py" ]; then
    echo "MiSTer-TATE setup: first run"
    echo
    echo "Getting the script from GitHub"
    if ! python3 - "$UPDATES" "$SCRIPTS" <<'PY'
import hashlib, json, os, shutil, subprocess, sys, zipfile
def stop(why): print(f"\n\nDOWNLOAD FAILED\n  What happened:  {why}", flush=True); sys.exit(1)
updates, scripts = sys.argv[1], sys.argv[2]
ca = ["--cacert", "/etc/ssl/certs/cacert.pem"] if os.path.isfile("/etc/ssl/certs/cacert.pem") else []
tmp = os.path.join(scripts, ".mister-tate.tmp")
def get(url, dst):
    try: r = subprocess.run(["curl", "-fsSL", "--retry", "3", "--connect-timeout", "15", "--speed-limit", "1024", "--speed-time", "60"] + ca + ["-o", dst, url],
                            stderr=subprocess.PIPE)
    except OSError: stop("curl is missing on this MiSTer")
    if r.returncode == 22 and b" 404" in r.stderr: stop("MiSTer-TATE is not published yet")
    if r.returncode == 22: stop("GitHub answered with an error")
    if r.returncode: stop("no answer from GitHub (offline?)")
try:
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    get(updates, os.path.join(tmp, "updates.json"))
    up = json.load(open(os.path.join(tmp, "updates.json")))
    stage = os.path.join(tmp, "stage")
    for n, part, what in ((1, "script", "Script"), (2, "data", "Game data")):
        p = up[part]; zp = os.path.join(tmp, part + ".zip")
        print(f"  {n} of 2  {what} {p['version']} ({p.get('size', 0) // 1024} KB) ...", end=" ", flush=True)
        get(p["url"], zp)
        if hashlib.sha256(open(zp, "rb").read()).hexdigest() != p["sha256"].lower(): stop(f"the {what.lower()} file is damaged")
        print("done", flush=True)
        with zipfile.ZipFile(zp) as z:      # everything into a staging folder first: never half-installed
            for i in z.infolist():
                if i.filename.startswith("/") or ".." in i.filename.split("/"): stop("bad path in the download: " + i.filename)
            z.extractall(stage, [i for i in z.infolist() if i.filename.startswith("vertical_menus/")])
    new = os.path.join(stage, "vertical_menus")
    if not os.path.isfile(os.path.join(new, "ui.py")): stop("the download is incomplete")
    os.makedirs(os.path.join(new, "cores"), exist_ok=True)
    with open(os.path.join(new, "cores", "cores.txt"), "w") as f: f.write("".join(c + "\n" for c in up["cores"].get("files", [])))
    with open(os.path.join(new, "versions.json"), "w") as f:
        json.dump({"script": up["script"]["version"], "data": up["data"]["version"], "cores": "", "data_rows": up["data"].get("rows", 0)}, f)
    dst = os.path.join(scripts, "vertical_menus")
    if not os.path.isdir(dst): os.rename(new, dst)
    else:                                   # a folder from before (cores, settings): the downloaded files replace theirs, the rest stays
        for root, _, files in os.walk(new):
            for f in files:
                s = os.path.join(root, f); d = os.path.join(dst, os.path.relpath(s, new))
                os.makedirs(os.path.dirname(d), exist_ok=True); os.replace(s, d)
except OSError as e: stop(f"the files could not be written (storage full?): {e}")
except (ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:     # a Wi-Fi login page, a cut or damaged file
    stop(f"the download is damaged or incomplete ({type(e).__name__})")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
PY
    then
        echo "  What changed:   nothing"
        echo "  What to do:     check the network and the free space,"
        echo "                  then run rt-tate-setup again"
        echo
        read -t 60 -n 1 -s -p "Press a key"
        exit 1
    fi
fi

# a script update that didn't finish or doesn't start: put the previous script back. Done here, not by vm.py,
# because the vm.py that failed can't be trusted to undo itself
rollback() {
    echo; echo "THE UPDATE DIDN'T START"
    python3 - "$DIR" "$1" <<'PY'
import json, os, shutil, sys, time
here, cut = sys.argv[1], sys.argv[2:] == ["cut"]; scripts = os.path.dirname(here); m = os.path.join(here, ".updated")
try: u = json.load(open(m))
except Exception: u = {}
bk = u.get("backup") or ""
if not os.path.isdir(bk): bk = os.path.join(here, "backup", os.path.basename(bk))
if not u or not os.path.basename(bk) or not os.path.isdir(bk): sys.exit(1)
for root, _, files in os.walk(bk):
    for f in files:
        s = os.path.join(root, f); d = os.path.join(scripts, os.path.relpath(s, bk))
        os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(s, d + ".tmp"); os.replace(d + ".tmp", d)
for n in u.get("added", []):            # files the update added (no earlier copy)
    try: os.remove(os.path.join(scripts, *n.split("/")))
    except OSError: pass
d = u.get("data") or {}; db = d.get("backup") or ""      # game data downloaded with that script: the earlier data back too
if db and not os.path.isdir(db): db = os.path.join(here, "backup", os.path.basename(db))
if db and os.path.isdir(db):
    for root, _, files in os.walk(db):
        for f in files:
            s = os.path.join(root, f); t = os.path.join(scripts, os.path.relpath(s, db))
            os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy2(s, t + ".tmp"); os.replace(t + ".tmp", t)
    for n in d.get("added", []):
        try: os.remove(os.path.join(scripts, *n.split("/")))
        except OSError: pass
vp = os.path.join(here, "versions.json")
try: v = json.load(open(vp))
except Exception: v = {}
if db and os.path.isdir(db): v["data"] = d.get("from", ""); v["data_rows"] = d.get("rows", 0)
v["script"] = u.get("from") or v.get("script", "")
if not cut: v["skip_script"] = u.get("to", "")     # failed to start: not offered again (a cut-off one is tried again)
with open(vp + ".tmp", "w") as f: f.write(json.dumps(v)); f.flush(); os.fsync(f.fileno())
os.replace(vp + ".tmp", vp); os.remove(m)
print(f"  What happened:  script {u.get('to')} " + ("was cut off while it was put in place" if cut else "failed to start"))
print(f"  What changed:   script {u.get('from')} is back\n  What to do:     nothing, the menu opens now", flush=True)
with open(os.path.join(here, "update.log"), "a") as f:
    f.write(time.strftime("%Y-%m-%d %H:%M:%S") + f" script {u.get('to')} " + ("update cut off" if cut else "failed to start") + f": back to {u.get('from')}\n")
PY
}
updating() { [ -f "$DIR/.updated" ] && grep -q '"state": "swapping"' "$DIR/.updated"; }

if updating; then rollback cut || { echo "  The previous script could not be put back: see Scripts/vertical_menus/backup"; exit 1; }; fi
python3 "$DIR/ui.py" "$@"; rc=$?
# the menu clears .updated as soon as it is on screen: still there = the new script never came up (also with exit code 0),
# unless it was ended from outside (129: the connection closed, 143: a second copy took over)
if [ -f "$DIR/.updated" ] && [ $rc != 129 ] && [ $rc != 143 ]; then
    rollback || { echo "  The previous script could not be put back: see Scripts/vertical_menus/backup"; exit 1; }
    exec python3 "$DIR/ui.py" "$@"
fi
exit $rc
