"""fire.py /ext/subghz/<file>.sub  -- set target, trigger garagetx (TRANSMITS), report result + key change."""
import sys, os, time, tempfile, re
WIFI = r"C:\Users\aemar\Documents\Archive\Flipper\wifi_rescue"
sys.path.insert(0, WIFI)
from upload import Flip, find

FAP_PATH = "/ext/apps/Sub-GHz/garagetx.fap"


def keyline(s):
    m = re.search(r"Key: ([0-9A-F ]+)", s)
    return m.group(1).strip() if m else "?"


def main():
    sub = sys.argv[1]
    fl = Flip(find()); fl.start()
    fd, tmp = tempfile.mkstemp()
    os.write(fd, sub.encode()); os.close(fd)
    try:
        fl.send(tmp, "/ext/apps_data/garagetx/target.txt")
    finally:
        os.unlink(tmp)
    fl.cmd('storage remove "/ext/apps_data/garagetx/last.txt"')
    before = keyline(fl.cmd('storage read "%s"' % sub))
    print("firing", sub)
    fl.cmd('loader open "%s"' % FAP_PATH)
    time.sleep(2)
    print("result :", fl.cmd('storage read "/ext/apps_data/garagetx/last.txt"').strip().splitlines()[-2] if "Size" in fl.cmd('storage read "/ext/apps_data/garagetx/last.txt"') else "n/a")
    after = keyline(fl.cmd('storage read "%s"' % sub))
    print("key before:", before)
    print("key after :", after)
    print("CHANGED" if before != after else "NO CHANGE")
    fl.p.close()


if __name__ == "__main__":
    main()
