"""
Garage web button (v1) - serves a phone page on the home Wi-Fi and, on a button press,
tells the Flipper to transmit a saved Security+ remote via the garagetx FAP.

Run (on the laptop the Flipper is plugged into):
    .venv\\Scripts\\python.exe garage\\server\\garage_server.py

Then open the printed http://<laptop-ip>:8080 URL on a phone on the same Wi-Fi.
On iPhone: Share -> Add to Home Screen for a one-tap icon.
"""
import os, sys, time, json, socket, threading, tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root, where flipper.py lives
from flipper import Flip, find

# ------------------------- CONFIG (edit these) -------------------------
GARAGE_PIN = os.environ.get("GARAGE_PIN", "CHANGE_ME")  # set via env var, or edit here. Required on every press.
PORT = 8080
DOORS = {                     # button -> saved remote on the Flipper
    "right": "/ext/subghz/Rightfixed.sub",   # unique remote, paired into the RIGHT opener
    "left":  "/ext/subghz/Leftfixed.sub",    # unique remote, paired into the LEFT opener
    "both":  "/ext/subghz/Middle.sub",       # unique remote, paired into BOTH openers
}
# -----------------------------------------------------------------------

FAP_PATH = "/ext/apps/Sub-GHz/garagetx.fap"
TARGET = "/ext/apps_data/garagetx/target.txt"
RESULT = "/ext/apps_data/garagetx/last.txt"


class Flipper:
    def __init__(self):
        self.fl = None
        self.lock = threading.Lock()

    def _ensure(self):
        if self.fl is not None:
            return
        port = find()
        if not port:
            raise RuntimeError("Flipper not found on USB")
        self.fl = Flip(port)
        self.fl.start()

    def _reset(self):
        try:
            self.fl.p.close()
        except Exception:
            pass
        self.fl = None

    def fire(self, subpath):
        with self.lock:
            last = "error"
            for attempt in range(2):
                try:
                    self._ensure()
                    fd, tmp = tempfile.mkstemp()
                    os.write(fd, subpath.encode())
                    os.close(fd)
                    try:
                        self.fl.send(tmp, TARGET)
                    finally:
                        os.unlink(tmp)
                    self.fl.cmd('storage remove "%s"' % RESULT)
                    self.fl.cmd('loader open "%s"' % FAP_PATH)
                    deadline = time.time() + 3.5
                    while time.time() < deadline:
                        r = self.fl.cmd('storage read "%s"' % RESULT)
                        if "OK " in r:
                            return True, "sent"
                        if "ERR" in r:
                            return False, "flipper: " + r.replace("\r\n", " ").strip()[-40:]
                        time.sleep(0.25)
                    return False, "no confirmation from flipper"
                except Exception as e:
                    last = str(e)
                    self._reset()
                    time.sleep(0.3)
            return False, last


FLIPPER = Flipper()

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Garage">
<meta name="theme-color" content="#111418">
<title>Garage</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; height: 100%; }
  body {
    font-family: -apple-system, system-ui, sans-serif;
    background: #111418; color: #f2f4f7;
    display: flex; flex-direction: column; align-items: center;
    padding: max(16px, env(safe-area-inset-top)) 16px max(16px, env(safe-area-inset-bottom));
    user-select: none; -webkit-user-select: none; touch-action: manipulation;
  }
  h1 { font-size: 20px; font-weight: 650; margin: 8px 0 2px; letter-spacing: .3px; }
  .sub { color: #8b94a3; font-size: 13px; margin-bottom: 18px; }
  .wrap { width: 100%; max-width: 440px; display: flex; flex-direction: column; gap: 14px; }
  .btn {
    position: relative; overflow: hidden; border: 1px solid #2a2f37; border-radius: 18px;
    background: #1a1f26; color: #fff; font-size: 22px; font-weight: 650;
    padding: 34px 20px; text-align: left; cursor: pointer;
  }
  .btn .hint { display:block; font-size: 12px; font-weight: 500; color: #8b94a3; margin-top: 4px; }
  .btn .name { font-size: 22px; font-weight: 650; vertical-align: middle; }
  .btn .car  { display:inline-flex; align-items:center; justify-content:center; width: 46px; height: 46px;
               margin-right: 14px; vertical-align: middle; background:#fff; border-radius: 10px; padding: 5px; box-sizing: border-box; }
  .btn .car img { max-width: 100%; max-height: 100%; object-fit: contain; display:block; }
  .btn .car.emoji { background: transparent; font-size: 34px; line-height: 1; }
  .btn .fill {
    position: absolute; inset: 0; width: 0%; background: #2f6fed; opacity: .32;
    transition: width 0s linear;
  }
  .btn.right { border-color: #2d5a8a; }
  .btn.left  { border-color: #2d6a4f; }
  .btn.both  { border-color: #6a4a2d; }
  .btn:active { transform: scale(.995); }
  #gate { width: 100%; max-width: 440px; }
  input[type=password] {
    width: 100%; font-size: 24px; text-align: center; letter-spacing: 8px;
    padding: 16px; border-radius: 14px; border: 1px solid #2a2f37;
    background: #1a1f26; color: #fff; margin-bottom: 12px;
  }
  button.go { width: 100%; font-size: 18px; font-weight: 600; padding: 16px; border-radius: 14px;
    border: none; background: #2f6fed; color: #fff; cursor: pointer; }
  #status { min-height: 22px; margin-top: 16px; font-size: 15px; text-align: center; }
  .ok { color: #46c27a; } .err { color: #ef6b6b; }
  .foot { color:#5a626e; font-size:11px; margin-top:auto; padding-top:20px; text-align:center;}
</style>
</head>
<body>
  <h1>Garage</h1>
  <div class="sub">press &amp; hold a button</div>

  <div id="gate" style="display:none">
    <input id="pin" type="password" inputmode="numeric" placeholder="PIN" autocomplete="off">
    <button class="go" onclick="savePin()">Unlock</button>
  </div>

  <div id="pad" class="wrap" style="display:none">
    <div class="btn right" data-door="right"><div class="fill"></div><span class="car emoji">\U0001F351</span><span class="name">Tesla</span><span class="hint">hold to open / close</span></div>
    <div class="btn left"  data-door="left"><div class="fill"></div><span class="car"><img src="/assets/mercedes-benz-logo-png_seeklogo-332844.png" alt="Mercedes"></span><span class="name">Roxanne</span><span class="hint">hold to open / close</span></div>
    <div class="btn both"  data-door="both"><div class="fill"></div>Both doors<span class="hint">hold to open / close</span></div>
  </div>

  <audio id="roxanne" src="/assets/roxanne.mp3" preload="none"></audio>
  <div id="status"></div>
  <div class="foot">on your home Wi-Fi only</div>

<script>
const HOLD = 650;
function pin(){ return sessionStorage.getItem('pin') || ''; }
function savePin(){ sessionStorage.setItem('pin', document.getElementById('pin').value); show(); }
function show(){
  const has = pin().length > 0;
  document.getElementById('gate').style.display = has ? 'none' : 'block';
  document.getElementById('pad').style.display  = has ? 'flex' : 'none';
}
function setStatus(t, cls){ const s=document.getElementById('status'); s.textContent=t; s.className=cls||''; }

// Roxanne: play a user-supplied /assets/roxanne.mp3 if present, else speak the name.
function speakRoxanne(){ try{ speechSynthesis.cancel(); const u=new SpeechSynthesisUtterance('Roxanne'); u.rate=0.85; speechSynthesis.speak(u); }catch(e){} }
function sayRoxanne(){ const a=document.getElementById('roxanne'); if(a){ a.currentTime=0; a.play().catch(()=>speakRoxanne()); } else { speakRoxanne(); } }

async function fire(door){
  setStatus('sending\u2026');
  try{
    const r = await fetch('/fire', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({door, pin: pin()})});
    const j = await r.json();
    if(j.ok){ setStatus('\u2713 '+door+' sent', 'ok'); }
    else if(j.error==='pin'){ sessionStorage.removeItem('pin'); show(); setStatus('wrong PIN','err'); }
    else { setStatus('\u2717 '+(j.error||'failed'), 'err'); }
  }catch(e){ setStatus('\u2717 no connection to base', 'err'); }
}

document.querySelectorAll('.btn').forEach(btn=>{
  let t=null, fired=false;
  const fill=btn.querySelector('.fill');
  const start=(e)=>{ e.preventDefault(); if(btn.dataset.door==='left') sayRoxanne(); fired=false; fill.style.transition='width '+HOLD+'ms linear'; fill.style.width='100%';
    t=setTimeout(()=>{ fired=true; navigator.vibrate&&navigator.vibrate(30); fire(btn.dataset.door); reset(); }, HOLD); };
  const reset=()=>{ clearTimeout(t); fill.style.transition='width .12s'; fill.style.width='0%'; };
  const cancel=()=>{ if(!fired) setStatus(''); reset(); };
  btn.addEventListener('pointerdown', start);
  btn.addEventListener('pointerup', cancel);
  btn.addEventListener('pointerleave', cancel);
  btn.addEventListener('pointercancel', cancel);
  btn.addEventListener('contextmenu', e=>e.preventDefault());
});
show();
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE)
        elif self.path.startswith("/assets/"):
            self._send_asset(self.path[len("/assets/"):])
        else:
            self._send(404, "not found")

    def _send_asset(self, name):
        name = os.path.basename(name.split("?")[0])
        path = os.path.join(HERE, "assets", name)
        if not name or not os.path.isfile(path):
            self._send(404, "not found")
            return
        ext = os.path.splitext(name)[1].lower()
        ctype = {".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg",
                 ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}.get(ext, "application/octet-stream")
        with open(path, "rb") as f:
            self._send(200, f.read(), ctype)

    def do_POST(self):
        if self.path != "/fire":
            self._send(404, "not found")
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self._send(400, json.dumps({"ok": False, "error": "bad request"}), "application/json")
            return
        if data.get("pin") != GARAGE_PIN:
            self._send(200, json.dumps({"ok": False, "error": "pin"}), "application/json")
            return
        door = data.get("door")
        if door not in DOORS:
            self._send(200, json.dumps({"ok": False, "error": "unknown door"}), "application/json")
            return
        ok, msg = FLIPPER.fire(DOORS[door])
        self._send(200, json.dumps({"ok": ok, "error": None if ok else msg}), "application/json")


def lan_ips():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    return sorted(i for i in ips if not i.startswith("127."))


def main():
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("Garage server running. Open one of these on a phone on the same Wi-Fi:")
    for ip in lan_ips():
        print("    http://%s:%d" % (ip, PORT))
    print("    (local test: http://localhost:%d )" % PORT)
    print("PIN:", GARAGE_PIN, " - change GARAGE_PIN at the top of this file.")
    print("Flipper must be plugged in, on its home screen. Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
