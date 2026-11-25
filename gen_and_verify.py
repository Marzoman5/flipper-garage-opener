"""Install garagegen.fap, run it to create Rightfixed/Leftfixed, and print all remote keys. No TX."""
import sys, os, time, re
WIFI = r"C:\Users\aemar\Documents\Archive\Flipper\wifi_rescue"
sys.path.insert(0, WIFI)
from upload import Flip, find

GEN_FAP = r"C:\Users\aemar\Documents\Archive\Flipper\garage\fap\garagegen\dist\garagegen.fap"


def field(s, name):
    m = re.search(name + r": ([^\r\n]+)", s)
    return m.group(1).strip() if m else "?"


def main():
    fl = Flip(find()); fl.start()
    fl.cmd('storage mkdir "/ext/apps/Sub-GHz"')
    fl.cmd('storage mkdir "/ext/apps_data/garagetx"')
    print("install:", "OK" if fl.send(GEN_FAP, "/ext/apps/Sub-GHz/garagegen.fap") else "FAIL")
    fl.cmd('storage remove "/ext/apps_data/garagetx/last.txt"')
    fl.cmd('loader open "/ext/apps/Sub-GHz/garagegen.fap"')
    time.sleep(1.5)
    res = fl.cmd('storage read "/ext/apps_data/garagetx/last.txt"')
    print("gen result:", "GEN" + res.split("GEN", 1)[1].split("\r")[0] if "GEN" in res else res.strip())
    print("--- all remotes ---")
    for r in ("Rightfixed", "Leftfixed", "Middle", "Gright", "Gleft"):
        out = fl.cmd('storage read "/ext/subghz/%s.sub"' % r)
        if "Protocol" in out:
            print("%-11s Proto=%s Freq=%s Key=%s" % (
                r, field(out, "Protocol"), field(out, "Frequency"), field(out, "Key")))
        else:
            print("%-11s (missing)" % r)
    fl.p.close()


if __name__ == "__main__":
    main()
