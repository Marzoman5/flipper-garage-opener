"""Minimal serial control for a Flipper Zero over USB.

Self-contained: the only dependency is pyserial (`pip install pyserial`).
`find()` locates the Flipper's COM/tty port; `Flip` runs CLI commands and uploads files.
"""
import os
import time
import hashlib
import serial
import serial.tools.list_ports

FLIPPER_VID = 0x0483
FLIPPER_PID = 0x5740


def L(m):
    print(time.strftime("%H:%M:%S ") + m, flush=True)


def find():
    """Return the serial device name of the first attached Flipper Zero, or None."""
    for p in serial.tools.list_ports.comports():
        if p.vid == FLIPPER_VID and p.pid == FLIPPER_PID:
            return p.device
    return None


class Flip:
    def __init__(self, port):
        self.p = serial.Serial(port, 230400, timeout=1)

    def until(self, tok, timeout=30):
        buf = b""
        t0 = time.time()
        while tok not in buf:
            d = self.p.read(max(1, self.p.in_waiting))
            if d:
                buf += d
            elif time.time() - t0 > timeout:
                raise TimeoutError("waiting for %r, got %r" % (tok, buf[-200:]))
        return buf

    def start(self):
        """Wake the CLI and wait for the prompt."""
        self.p.reset_input_buffer()
        self.p.write(b"\x03\r")
        time.sleep(0.5)
        self.p.reset_input_buffer()
        self.p.write(b"device_info\r")
        self.until(b"hardware_model")
        self.until(b">: ")

    def cmd(self, c, timeout=30):
        """Run one CLI command and return everything up to the next prompt."""
        self.p.write(c.encode() + b"\r")
        return self.until(b">: ", timeout).decode(errors="replace")

    def send(self, local, remote):
        """Upload a local file to `remote` on the Flipper SD card, verified by md5."""
        size = os.path.getsize(local)
        done = 0
        last = 0
        t0 = time.time()
        self.cmd('storage remove "%s"' % remote)
        with open(local, "rb") as f:
            while True:
                ch = f.read(8192)
                if not ch:
                    break
                self.p.write(('storage write_chunk "%s" %d\r' % (remote, len(ch))).encode())
                a = self.until(b"Ready", 20)
                if b"Storage error" in a:
                    raise RuntimeError(a.decode(errors="replace"))
                self.p.write(ch)
                a = self.until(b">: ", 60)
                if b"Storage error" in a:
                    raise RuntimeError(a.decode(errors="replace"))
                done += len(ch)
                if done - last >= 1 << 20 or done == size:
                    last = done
                    L("  %s: %d/%d KB (%.0f KB/s)" % (
                        os.path.basename(local), done >> 10, size >> 10,
                        done / 1024 / max(0.1, time.time() - t0)))
        md5 = hashlib.md5(open(local, "rb").read()).hexdigest()
        r = self.cmd('storage md5 "%s"' % remote, 900)
        ok = md5 in r
        L("  md5 %s: %s" % (remote, "OK" if ok else "MISMATCH " + r[-120:]))
        return ok

    def close(self):
        try:
            self.p.close()
        except Exception:
            pass
