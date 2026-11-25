"""Install garagetx.fap and run a NO-TRANSMIT launch test (bogus target -> ERR read).
Also prints the Protocol/Freq/Key of the three saved remotes. Does NOT move any door."""
import sys, os, time, tempfile
WIFI = r"C:\Users\aemar\Documents\Archive\Flipper\wifi_rescue"
sys.path.insert(0, WIFI)
from upload import Flip, find

FAP = r"C:\Users\aemar\Documents\Archive\Flipper\garage\fap\garagetx\dist\garagetx.fap"
REMOTES = ["/ext/subghz/Gright.sub", "/ext/subghz/Gleft.sub", "/ext/subghz/Middle.sub"]


def write_text(fl, remote, text):
    fd, tmp = tempfile.mkstemp()
    os.write(fd, text.encode())
    os.close(fd)
    try:
        fl.send(tmp, remote)
    finally:
        os.unlink(tmp)


def main():
    port = find()
    if not port:
        print("Flipper not found"); return 1
    fl = Flip(port); fl.start()
    print("fw:", " ".join(l.strip() for l in fl.cmd("device_info").splitlines()
                           if "firmware_version" in l or "firmware_api" in l))
    for d in ("/ext/apps", "/ext/apps/Sub-GHz", "/ext/apps_data", "/ext/apps_data/garagetx"):
        fl.cmd('storage mkdir "%s"' % d)
    print("--- installing fap ---")
    fl.send(FAP, "/ext/apps/Sub-GHz/garagetx.fap")

    print("--- saved remotes (serials should all differ) ---")
    for r in REMOTES:
        out = fl.cmd('storage read "%s"' % r)
        fields = [l.strip() for l in out.splitlines() if any(
            k in l for k in ("Protocol", "Frequency", "Preset", "Key"))]
        print(r, "::", " | ".join(fields))

    print("--- NO-TX launch test (bogus target) ---")
    write_text(fl, "/ext/apps_data/garagetx/target.txt", "/ext/subghz/__none__.sub")
    fl.cmd('storage remove "/ext/apps_data/garagetx/last.txt"')
    print("loader open:", fl.cmd("loader open garagetx").strip())
    time.sleep(2.5)
    print("loader info:", fl.cmd("loader info").strip())
    print("last.txt:", fl.cmd('storage read "/ext/apps_data/garagetx/last.txt"').strip())
    fl.p.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
