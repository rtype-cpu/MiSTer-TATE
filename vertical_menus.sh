#!/bin/bash
# MiSTer-TATE: vertical game menus for a rotated arcade CRT (MiSTer Scripts menu).
# Install: copy this one file to /media/fat/Scripts and run it from the Scripts menu. The first run
# downloads the script and the game data from GitHub (updates.json on the main branch names the
# latest of each, with its sha256) into Scripts/vertical_menus/, then opens the menu. The modified
# cores are downloaded at Install, only when "Install modified cores" is ticked. Later runs check
# for a newer script or game data at start (a few seconds at most; More settings turns it off).
# If an updated script fails to start, the previous one is put back.
# Text-only menu: VM_PLAIN=1. Command line: python3 vertical_menus/vm.py help
REPO="rtype-cpu/MiSTer-TATE"
UPDATES="${VM_UPDATES_URL:-https://raw.githubusercontent.com/$REPO/main/updates.json}"
SCRIPTS="$(dirname "$(readlink -f "$0")")"
DIR="$SCRIPTS/vertical_menus"

if [ ! -f "$DIR/ui.py" ]; then
    echo "MiSTer-TATE: first run."
    echo "Downloading from GitHub..."
    if ! python3 - "$UPDATES" "$SCRIPTS" <<'PY'
import hashlib, json, os, shutil, subprocess, sys, zipfile
updates, scripts = sys.argv[1], sys.argv[2]
ca = ["--cacert", "/etc/ssl/certs/cacert.pem"] if os.path.isfile("/etc/ssl/certs/cacert.pem") else []
tmp = os.path.join(scripts, ".mister-tate.tmp")
def get(url, dst):
    r = subprocess.run(["curl", "-fsSL", "--retry", "3", "--connect-timeout", "15", "--max-time", "300"] + ca + ["-o", dst, url],
                       stderr=subprocess.PIPE)
    if r.returncode == 22: sys.exit("MiSTer-TATE is not published on GitHub yet.")
    if r.returncode: sys.exit("Could not reach GitHub. Check the network.")
shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
try:
    get(updates, os.path.join(tmp, "updates.json"))
    up = json.load(open(os.path.join(tmp, "updates.json")))
    stage = os.path.join(tmp, "stage")
    for part, what in (("script", "Script"), ("data", "Game data")):
        p = up[part]; zp = os.path.join(tmp, part + ".zip")
        print(f"{what} {p['version']} ({p.get('size', 0) // 1024} KB)")
        get(p["url"], zp)
        if hashlib.sha256(open(zp, "rb").read()).hexdigest() != p["sha256"].lower(): sys.exit("The download is damaged (checksum differs).")
        with zipfile.ZipFile(zp) as z:      # everything into a staging folder first: never half-installed
            for i in z.infolist():
                if i.filename.startswith("/") or ".." in i.filename.split("/"): sys.exit("Bad path in the download: " + i.filename)
            z.extractall(stage, [i for i in z.infolist() if i.filename.startswith("vertical_menus/")])
    new = os.path.join(stage, "vertical_menus")
    if not os.path.isfile(os.path.join(new, "ui.py")): sys.exit("The download is incomplete.")
    os.makedirs(os.path.join(new, "cores"), exist_ok=True)
    open(os.path.join(new, "cores", "cores.txt"), "w").write("".join(f + "\n" for f in up["cores"].get("files", [])))
    json.dump({"script": up["script"]["version"], "data": up["data"]["version"], "cores": ""}, open(os.path.join(new, "versions.json"), "w"))
    dst = os.path.join(scripts, "vertical_menus")
    if not os.path.isdir(dst): os.rename(new, dst)
    else:                                   # a folder from before (cores, settings): add what's missing, keep the rest
        for root, _, files in os.walk(new):
            for f in files:
                s = os.path.join(root, f); d = os.path.join(dst, os.path.relpath(s, new))
                if not os.path.exists(d) or f.endswith(".py") or f in ("versions.json", "cores.txt"):
                    os.makedirs(os.path.dirname(d), exist_ok=True); os.replace(s, d)
    print("Done: Scripts/vertical_menus")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
PY
    then
        echo
        echo "Nothing was changed."
        echo "Run this script again later."
        read -t 60 -n 1 -s -p "Press a key"
        exit 1
    fi
fi

python3 "$DIR/ui.py" "$@"; rc=$?
# a script update that fails to start: put the previous script back and start that
if [ $rc -ne 0 ] && [ -f "$DIR/.updated" ]; then
    echo "The updated script failed to start."
    echo "Going back to the previous version..."
    python3 "$DIR/vm.py" rollback || { echo "Rollback failed: see Scripts/vertical_menus/backup"; exit 1; }
    exec python3 "$DIR/ui.py" "$@"
fi
exit $rc
