# Flipper Garage Opener

Open the garage doors from a phone, over the home Wi-Fi, using a **Flipper Zero** as the
remote. A small web page runs on an always-on PC that has the Flipper plugged in by USB;
tapping a button tells the Flipper to transmit a saved garage remote.

Works with **LiftMaster / Chamberlain Security+ (version 1)** openers — the kind that use a
remote with a **purple Learn button** (315 MHz rolling code).

## How it works

```
phone (home Wi-Fi)  ->  garage_server.py (PC)  ->  USB  ->  Flipper  ->  RF  ->  opener
```

- `garage_server.py` serves a phone page with **Right / Left / Both** buttons (press-and-hold, PIN-locked).
- On a press it writes the chosen remote's path to the Flipper and launches **`garagetx.fap`**.
- `garagetx.fap` transmits that saved Security+ remote and **advances the rolling counter and
  saves it back** — the whole reason a plain "send the file" approach fails (an opener rejects
  a repeated code). This is the same thing the Flipper's own "Send" screen does.

## One-time setup

**On the Flipper**
1. Flash **Unleashed** firmware and set the region (the official firmware blocks the TX this needs).
2. Copy `prebuilt/garagetx.fap` to the SD card at `/ext/apps/Sub-GHz/garagetx.fap`
   (or build it: `cd fap/garagetx && python -m ufbt`).
3. For **each door**, make a remote on the Flipper: **Sub-GHz -> Add Manually -> Security+ 1.0**,
   and save it (e.g. `Rightfixed`, `Leftfixed`). Make a third for "both" if you want one button
   that opens both.
4. **Pair** each remote: at that opener tap the purple **Learn** button once, then on the Flipper
   open the saved remote and **hold Send until the opener's light flashes**. Learn each one
   standing at its own opener.

   > Make the remotes with **Add Manually** on the Flipper. Each gets its own random serial, so it
   > never disturbs your physical fobs. (`fap/garagegen` was an experiment to generate them on the
   > PC — it is **not reliable**, don't use it.)

**On the PC** (always-on, Flipper plugged in, near the garage)
1. Install Python 3, then `pip install -r requirements.txt` (just pyserial).
2. Edit the top of `server/garage_server.py`: set your **PIN** and map each button to the saved
   remote's filename in `DOORS`.
3. Run it:
   ```
   # PowerShell: set a PIN for this run, then start the server
   $env:GARAGE_PIN = "1234"
   python server/garage_server.py
   ```
4. It prints a `http://<pc-ip>:8080` URL. Open that on a phone on the same Wi-Fi, enter the PIN,
   and on iPhone use **Share -> Add to Home Screen** for a one-tap icon.

## Config (top of `server/garage_server.py`)

- `GARAGE_PIN` — required on every press. Set via the `GARAGE_PIN` env var, or edit the default.
- `DOORS` — button name -> saved remote path on the Flipper (`/ext/subghz/<name>.sub`).
- `PORT` — default 8080.

## Notes / limits

- Home Wi-Fi only. For remote access, put the PC on something like Tailscale — don't expose it to the internet.
- The PC must stay on with the Flipper plugged in and sitting on its home screen.
- Only the rolling **counter** lives in the `.sub` files on the Flipper; this repo contains no keys.

## Files

- `server/garage_server.py` — the web server + phone page.
- `flipper.py` — self-contained Flipper serial control (needs only pyserial); used by every script.
- `fap/garagetx/` — source for the send-and-roll Flipper app. `prebuilt/garagetx.fap` is the built copy.
- `fap/garagegen/` — experimental key generator (unreliable; use Add Manually instead).
- `deploy.py` — install the prebuilt FAP onto the Flipper. `fire.py`, `gen_and_verify.py` — setup/test helpers.
