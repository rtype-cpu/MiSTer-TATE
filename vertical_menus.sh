#!/bin/bash
# MiSTer-TATE: vertical game menus for a rotated arcade CRT (MiSTer Scripts menu).
# Install: copy this one file to /media/fat/Scripts and run it from the Scripts menu. The first run
# downloads the script and game data (not the cores) from the latest GitHub release into
# Scripts/vertical_menus/, checks its sha256, then opens the menu. The modified cores are downloaded
# at Install, only when "Install modified cores" is ticked. Later runs open the menu at once;
# "Check for updates" in the menu gets newer releases.
# Text-only menu: VM_PLAIN=1. Command line: python3 vertical_menus/vm.py help
REPO="rtype-cpu/MiSTer-TATE"
URL="${VM_RELEASE_URL:-https://github.com/$REPO/releases/latest/download/}"
SCRIPTS="$(dirname "$(readlink -f "$0")")"
DIR="$SCRIPTS/vertical_menus"

if [ ! -f "$DIR/ui.py" ]; then
    echo "MiSTer-TATE: first run."
    echo "Downloading from GitHub..."
    if ! python3 - "$URL" "$SCRIPTS" <<'PY'
import hashlib, json, os, shutil, subprocess, sys, zipfile
url, scripts = sys.argv[1], sys.argv[2]
ca = ["--cacert", "/etc/ssl/certs/cacert.pem"] if os.path.isfile("/etc/ssl/certs/cacert.pem") else []
tmp = os.path.join(scripts, ".mister-tate.tmp")
def get(name, dst):
    r = subprocess.run(["curl", "-fsSL", "--retry", "3", "--connect-timeout", "15", "--max-time", "300"] + ca + ["-o", dst, url + name],
                       stderr=subprocess.PIPE)
    if r.returncode == 22: sys.exit("GitHub has no release of MiSTer-TATE yet.")
    if r.returncode: sys.exit("Could not reach GitHub. Check the network.")
shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
try:
    get("release.json", os.path.join(tmp, "release.json"))
    rel = json.load(open(os.path.join(tmp, "release.json")))
    zp = os.path.join(tmp, rel["zip"])
    print(f"Version {rel['script']}, game data {rel['data']}")
    print(f"{rel['zip']} ({rel.get('size', 0) // 1024} KB)")
    get(rel["zip"], zp)
    if hashlib.sha256(open(zp, "rb").read()).hexdigest() != rel["sha256"].lower(): sys.exit("The download is damaged (checksum differs).")
    stage = os.path.join(tmp, "stage")
    with zipfile.ZipFile(zp) as z:          # unpack everything into a staging folder first: never half-installed
        for i in z.infolist():
            if i.filename.startswith("/") or ".." in i.filename.split("/"): sys.exit("Bad path in the release: " + i.filename)
        z.extractall(stage, [i for i in z.infolist() if i.filename.startswith("vertical_menus/")])
    new = os.path.join(stage, "vertical_menus")
    if not os.path.isfile(os.path.join(new, "ui.py")): sys.exit("The release is incomplete.")
    dst = os.path.join(scripts, "vertical_menus")
    if not os.path.isdir(dst): os.rename(new, dst)
    else:                                   # a folder from before (cores, settings): add what's missing, keep the rest
        for root, _, files in os.walk(new):
            for f in files:
                s = os.path.join(root, f); d = os.path.join(dst, os.path.relpath(s, new))
                if not os.path.exists(d) or f.endswith(".py"):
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
exec python3 "$DIR/ui.py" "$@"
