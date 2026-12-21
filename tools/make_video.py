"""Records the Until Home demo video on a Kaggle CPU session (no GPU, nothing heavy on the laptop).

Headless Chromium (Playwright) drives the LIVE site at 1280x720 CSS px x1.5 = 1080p and is captured with the DevTools
screencast; Kokoro-82M (Apache-2.0) reads the voice-over one sentence at a time, so subtitles are timed exactly;
ffmpeg assembles the MP4. Subtitles, a cursor and key-number callouts are drawn by an overlay injected into the page.

Outputs: until_home_demo.mp4, until_home_demo.srt, contact_sheet.jpg, stills/<shot>.jpg, report.json.
"""
import asyncio
import base64
import glob
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

T0 = time.time()
SITE = os.environ.get("SITE", "https://sudharsan-velumani.github.io/until-home/")
VOICE = os.environ.get("VOICE", "af_heart")
MAX_VO_SECONDS = 150          # keeps the finished video under 3:00 with the on-screen actions
FPS = 30


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def sh(cmd):
    log("$", cmd[:150])
    if subprocess.run(cmd, shell=True).returncode:
        raise SystemExit(f"failed: {cmd}")


# ---------------------------------------------------------------- setup ------------------------------------------------
sh("apt-get -qq update > /dev/null 2>&1; DEBIAN_FRONTEND=noninteractive apt-get -qq install -y espeak-ng ffmpeg "
   "fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji > /dev/null 2>&1")
sh(f"{sys.executable} --version")
sh(f"{sys.executable} -m pip install -q soundfile playwright 2>&1 | tail -n 3")
sh(f"{sys.executable} -m playwright install --with-deps chromium > /dev/null 2>&1")
# Kokoro through kokoro-onnx (espeak phonemes, no spaCy: the PyTorch package's spaCy build fails on Python 3.13)
log("installing kokoro-onnx")
subprocess.run(f"{sys.executable} -m pip install -q kokoro-onnx 2>&1 | tail -n 2 || "
               f"{sys.executable} -m pip install -q --ignore-requires-python kokoro-onnx 2>&1 | tail -n 2", shell=True)
TTS_DIR = "/tmp/tts"
os.makedirs(TTS_DIR, exist_ok=True)
os.makedirs(os.path.expanduser("~/.config/fontconfig"), exist_ok=True)
with open(os.path.expanduser("~/.config/fontconfig/fonts.conf"), "w") as f:
    f.write("""<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>
 <alias><family>system-ui</family><prefer><family>Noto Sans</family><family>Noto Sans CJK SC</family><family>Noto Color Emoji</family></prefer></alias>
 <alias><family>sans-serif</family><prefer><family>Noto Sans</family><family>Noto Sans CJK SC</family><family>Noto Color Emoji</family></prefer></alias>
</fontconfig>""")
sh("fc-cache -f > /dev/null 2>&1; fc-match system-ui; fc-match sans-serif:lang=zh-cn")

import numpy as np                      # noqa: E402
import soundfile as sf                  # noqa: E402
from PIL import Image, ImageEnhance     # noqa: E402


def find(pattern):
    hits = glob.glob(f"/kaggle/input/**/{pattern}", recursive=True)
    assert hits, pattern
    return hits[0]


# live site must already serve the current version (translated wizard)
assert urllib.request.urlopen(SITE + "js/i18n_wizard.js", timeout=30).status == 200, "live site not updated"

# ---------------------------------------------------------------- inputs -----------------------------------------------
os.makedirs("inputs", exist_ok=True)
os.makedirs("frames", exist_ok=True)
os.makedirs("stills", exist_ok=True)
FIG = {k: find(f"figures/{k}.png") for k in ["cost_of_waiting", "sponsor_replay"]}
# rescuer photos: Oxford-IIIT Pet "miniature_pinscher_41" (CC BY-SA 4.0, not one of the demo animals);
# the blurry one is derived (motion blur, darker)
im = Image.open(find("cand/miniature_pinscher_5.jpg")).convert("RGB")
im.thumbnail((800, 800))
im.save("inputs/coklat_good.jpg", quality=90)
a = np.asarray(im).astype(float)
acc = np.zeros_like(a)
for k in range(21):
    acc += np.roll(a, k - 10, axis=1)
ImageEnhance.Brightness(Image.fromarray((acc / 21).astype("uint8"))).enhance(0.45).save("inputs/coklat_blurry.jpg", quality=80)
urllib.request.urlretrieve(SITE + "assets/demo/hitam.jpg", "inputs/hitam.jpg")   # an existing demo campaign's photo

# ---------------------------------------------------------------- script -----------------------------------------------
# (shown subtitle, spoken text or None = same). Numbers are spelled out where the voice would misread them.
SHOTS = [
    {"id": "home", "lines": [
        ("Tompok has been waiting 60 days for a home.", "Tompok has been waiting sixty days for a home."),
        ("Every one of those days, his rescuer pays for his food and vet care.", None)]},
    {"id": "cost", "callout": "RM9.75M of care<br><span>long-stayers: 28% of listings, 62% of food-and-care cost</span>", "lines": [
        ("Across 15,000 PetFinder.my listings, waiting adds up to almost RM10 million of care.",
         "Across fifteen thousand PetFinder dot my listings, waiting adds up to almost ten million ringgit of care."),
        ("Animals that wait over 100 days are 28% of listings, but 62% of the food and care cost.",
         "Animals that wait over a hundred days are twenty-eight percent of listings, but sixty-two percent of the food and care cost."),
        ("And donors give to the cutest animals: the ones adopted fastest.", None)]},
    {"id": "pet", "callout": "Wait model: AUC 0.79<br><span>tested on rescuers it never saw</span>", "lines": [
        ("Until Home turns each listing into a care budget.", None),
        ("A wait-time model predicts how long Tompok is likely to wait, and that becomes concrete items: "
         "the missing vaccine, deworming, and food for the days ahead.", None),
        ("Donors sponsor something specific, not a vague total.", None)]},
    {"id": "checkout", "callout": "Simulated payment<br><span>invented sponsor, nothing is charged</span>", "lines": [
        ("I sponsor three days of food.", None),
        ("Tompok is likely to wait a long time, so a sponsor doubles the gift.", None),
        ("The match only goes to animals the model expects to wait.", None)]},
    {"id": "replay", "callout": "75% vs 33% vs 13%<br><span>replay on 14,993 real listings</span>", "lines": [
        ("We replayed this on the real data.", None),
        ("With our ranking, 75% of the matching money reaches animals that really waited 100+ days.",
         "With our ranking, seventy-five percent of the matching money reaches animals that really waited a hundred days or more."),
        ("Picking at random: 33%. Cutest first: 13%.", "Picking at random: thirty-three percent. Cutest first: thirteen percent.")]},
    {"id": "wizard", "callout": "Photo model: 21 MB<br><span>runs on the rescuer's device</span>", "lines": [
        ("Rescuers start a campaign right in the browser.", None),
        ("A photo model runs on the device itself. It flags the blurry photo and picks the better one as the cover.", None),
        ("Then it predicts the waiting time and builds the budget.", None),
        ("We only give advice that held up when we compared listings by the same rescuer: "
         "a better cover photo, and no adoption fee.", None),
        ("A longer description did not help, so we don't claim it does.", None)]},
    {"id": "trust", "callout": "Near-duplicate check<br><span>97-100% of edited copies caught</span>", "lines": [
        ("Fake rescue appeals often reuse someone else's photos.", None),
        ("1.8% of animals in the data share a photo with another rescuer's listing.",
         "One point eight percent of animals in the data share a photo with another rescuer's listing."),
        ("Until Home catches re-uploads, even cropped, mirrored or with text added, and holds them for review.", None)]},
    {"id": "admin", "callout": None, "lines": [
        ("Held campaigns wait here for a person to check.", None),
        ("The checkout also limits card testing: of 20 rapid attempts, only one gets through.",
         "The checkout also limits card testing: of twenty rapid attempts, only one gets through.")]},
    {"id": "lang", "callout": "RM41.60 cost / RM480 raised<br><span>per 1,000 users a month</span>", "lines": [
        ("The site works in Malay and Chinese.", None),
        ("Because the models run in the browser, inference costs nothing.", None),
        ("Per 1,000 users, running costs are about RM42, against RM480 raised.",
         "Per thousand users, running costs are about forty-two ringgit, against four hundred and eighty ringgit raised.")]},
    {"id": "end", "callout": None, "lines": [
        ("Until Home: so the animals that wait longest get help first.", None)]},
]
LEAD, GAP, TAIL = 0.45, 0.28, 0.6     # seconds: before the first line, between lines, after the last line

# ---------------------------------------------------------------- voice-over -------------------------------------------
ENGINE = None
try:
    from kokoro_onnx import Kokoro  # noqa: E402
    rel = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
    log("kokoro-onnx imported; downloading model files")
    for fn in ["kokoro-v1.0.onnx", "voices-v1.0.bin"]:
        if not os.path.exists(f"{TTS_DIR}/{fn}"):
            urllib.request.urlretrieve(rel + fn, f"{TTS_DIR}/{fn}")
    log("model files ready")
    kk = Kokoro(f"{TTS_DIR}/kokoro-v1.0.onnx", f"{TTS_DIR}/voices-v1.0.bin")
    SR = kk.create("Test.", voice=VOICE, speed=1.0, lang="en-us")[1]
    ENGINE = f"Kokoro-82M ({VOICE})"

    def raw_synth(text, speed):
        return np.asarray(kk.create(text, voice=VOICE, speed=speed, lang="en-us")[0])
except Exception as e:                                          # fallback: Piper (MIT), en_US lessac high
    log("Kokoro unavailable:", repr(e)[:300])
    sh(f"{sys.executable} -m pip install -q piper-tts 2>&1 | tail -n 3")
    sh(f"{sys.executable} -m piper.download_voices en_US-lessac-high --data-dir {TTS_DIR}")
    from piper import PiperVoice, SynthesisConfig  # noqa: E402
    pv = PiperVoice.load(glob.glob(f"{TTS_DIR}/**/en_US-lessac-high.onnx", recursive=True)[0])
    SR, ENGINE = pv.config.sample_rate, "Piper (en_US-lessac-high)"

    def raw_synth(text, speed):
        cfg = SynthesisConfig(length_scale=1.0 / speed)
        return np.concatenate([c.audio_float_array for c in pv.synthesize(text, syn_config=cfg)])
log("voice engine:", ENGINE)


def synth(text, speed):
    y = raw_synth(text, speed).astype(np.float32)
    nz = np.flatnonzero(np.abs(y) > 0.01)                      # trim silence at both ends
    return y[max(0, nz[0] - 600): nz[-1] + 1200] if len(nz) else y


def build_vo(speed):
    total = 0.0
    for s in SHOTS:
        t = LEAD
        s["vo"] = []
        for show, say in s["lines"]:
            y = synth(say or show, speed)
            s["vo"].append({"show": show, "start": t, "end": t + len(y) / SR, "audio": y})
            t += len(y) / SR + GAP
        s["vo_end"] = t - GAP
        total += s["vo_end"] - LEAD
    return total


speed = 1.0
total = build_vo(speed)
log(f"voice-over {total:.1f}s at speed {speed}")
if total > MAX_VO_SECONDS:
    speed = round(min(1.15, total / MAX_VO_SECONDS), 3)
    total = build_vo(speed)
    log(f"voice-over {total:.1f}s at speed {speed}")

# check intelligibility: transcribe every line with Whisper (small.en, CPU) and keep expected vs heard
try:
    sh(f"{sys.executable} -m pip install -q faster-whisper 2>&1 | tail -n 2")
    from faster_whisper import WhisperModel  # noqa: E402
    from math import gcd  # noqa: E402
    from scipy.signal import resample_poly  # noqa: E402
    wm = WhisperModel("small.en", device="cpu", compute_type="int8", download_root="/tmp/whisper")
    g = gcd(16000, SR)
    qa = []
    for s in SHOTS:
        for (show, say), ln in zip(s["lines"], s["vo"]):
            y16 = resample_poly(ln["audio"], 16000 // g, SR // g).astype(np.float32)
            segs, _ = wm.transcribe(y16, language="en", beam_size=5)
            qa.append({"expected": say or show, "heard": " ".join(x.text.strip() for x in segs)})
    json.dump(qa, open("voice_check.json", "w"), indent=1)
    log("voice check written:", len(qa), "lines")
except Exception as e:
    log("voice check skipped:", repr(e)[:300])

# ---------------------------------------------------------------- page overlay -----------------------------------------
OVERLAY_JS = r"""
(() => {
  if (window.__ovInit) return; window.__ovInit = true;
  const css = `
  #__cur{position:fixed;left:-60px;top:-60px;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;
    background:rgba(194,65,12,.25);border:2.5px solid #c2410c;z-index:2147483647;pointer-events:none;transition:transform .12s, background .12s}
  #__cur.down{transform:scale(.62);background:rgba(194,65,12,.6)}
  #__sub{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);width:max-content;max-width:880px;padding:8px 18px;
    border-radius:10px;background:rgba(17,24,39,.88);color:#fff;font:500 21px/1.38 "Noto Sans",system-ui,sans-serif;
    text-align:center;z-index:2147483645;pointer-events:none;opacity:0;transition:opacity .18s}
  #__call{position:fixed;left:22px;bottom:100px;max-width:380px;padding:10px 16px 11px 14px;border-radius:12px;background:#fff;
    color:#1f2328;border-left:6px solid #c2410c;box-shadow:0 8px 28px rgba(0,0,0,.2);font:700 21px/1.25 "Noto Sans",system-ui,sans-serif;
    z-index:2147483645;pointer-events:none;opacity:0;transform:translateY(10px);transition:opacity .35s, transform .35s}
  #__call span{display:block;font-weight:500;font-size:15px;color:#4b5563;margin-top:3px}
  #__call.on{opacity:1;transform:none}
  .__full{position:fixed;inset:0;background:#faf7f2;z-index:2147483640;display:flex;flex-direction:column;align-items:center;
    justify-content:center;opacity:0;transition:opacity .45s;font-family:"Noto Sans",system-ui,sans-serif;color:#1f2328}
  .__full.on{opacity:1}
  .__full img{max-width:84vw;max-height:70vh;transform:scale(1);transition-property:transform;transition-timing-function:linear}
  .__full .src{position:absolute;left:30px;top:24px;font-size:15px;font-weight:600;color:#6b7280}`;
  function mk() {
    if (!document.body || document.getElementById('__cur')) return;
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    for (const id of ['__cur', '__sub', '__call']) { const d = document.createElement('div'); d.id = id; document.body.appendChild(d); }
  }
  window.__sub = t => { mk(); const e = document.getElementById('__sub'); if (t) e.textContent = t; e.style.opacity = t ? 1 : 0; };
  window.__call = t => { mk(); const e = document.getElementById('__call'); if (t) { e.innerHTML = t; e.classList.add('on'); } else e.classList.remove('on'); };
  window.__fig = (src, label, ms) => new Promise(res => {
    mk(); document.getElementById('__cur').style.opacity = 0; const f = document.createElement('div'); f.className = '__full'; f.id = '__fig';
    f.innerHTML = `<div class="src">${label}</div><img alt="">`; document.body.appendChild(f);
    const img = f.querySelector('img');
    img.onload = () => setTimeout(() => { f.classList.add('on'); img.style.transitionDuration = ms + 'ms'; img.style.transform = 'scale(1.07)'; res(); }, 60);
    img.src = src; });
  window.__figOff = () => { document.getElementById('__cur').style.opacity = 1; const f = document.getElementById('__fig'); if (f) { f.classList.remove('on'); setTimeout(() => f.remove(), 600); } };
  window.__end = html => { mk(); document.getElementById('__cur').style.opacity = 0; const f = document.createElement('div'); f.className = '__full'; f.innerHTML = html;
    document.body.appendChild(f); setTimeout(() => f.classList.add('on'), 40); };
  document.addEventListener('mousemove', e => { mk(); const c = document.getElementById('__cur'); if (c) { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; } }, true);
  document.addEventListener('mousedown', () => document.getElementById('__cur')?.classList.add('down'), true);
  document.addEventListener('mouseup', () => document.getElementById('__cur')?.classList.remove('down'), true);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
})();
"""
SCROLL_JS = """([y, ms]) => new Promise(r => { const s = scrollY, t0 = performance.now();
  const f = t => { const k = Math.min(1, (t - t0) / ms), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
    scrollTo(0, s + (y - s) * e); k < 1 ? requestAnimationFrame(f) : r(); }; requestAnimationFrame(f); })"""
END_HTML = """<div style="font-size:28px;font-weight:700;color:#c2410c">🐾 Until Home</div>
<div style="font-size:50px;font-weight:800;margin:12px 0 30px;letter-spacing:-.01em">Help the animals that wait longest</div>
<div style="font-size:21px;line-height:1.9;text-align:left">
 <span style="color:#6b7280;display:inline-block;width:150px">Live demo</span><b>sudharsan-velumani.github.io/until-home</b><br>
 <span style="color:#6b7280;display:inline-block;width:150px">Notebook</span><b>kaggle.com/code/sudharsanvelumani/until-home</b><br>
 <span style="color:#6b7280;display:inline-block;width:150px">Code (MIT)</span><b>github.com/Sudharsan-Velumani/until-home</b></div>
<div style="font-size:13px;color:#6b7280;margin-top:38px;max-width:900px;text-align:center;line-height:1.6">
 Built for the PetFinder.my AI Fur Good hackathon; not affiliated with PetFinder.my. Payments are simulated and the sponsor is invented.
 Demo photos: Oxford-IIIT Pet Dataset (Parkhi et al. 2012, CC BY-SA 4.0). Voice: VOICE_CREDIT.</div>"""

END_HTML = END_HTML.replace("VOICE_CREDIT", "Kokoro-82M (Apache-2.0)" if ENGINE.startswith("Kokoro") else "Piper TTS")
page = None
CUR = [640.0, 360.0]
REPORT = {"errors": [], "speed": speed, "voice": ENGINE}


async def glide(x, y, ms=650):
    x0, y0 = CUR
    n = max(8, int(ms / 16))
    for i in range(1, n + 1):
        k = i / n
        e = k * k * (3 - 2 * k)
        await page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e)
        await asyncio.sleep(ms / 1000 / n)
    CUR[:] = [x, y]


async def scroll_to(y, ms=900):
    await page.evaluate(SCROLL_JS, [y, ms])


async def reveal(sel, block="center", ms=900):
    """Smoothly scroll so the element sits in the clear part of the screen (above the subtitles)."""
    y = await page.evaluate("""([s, b]) => { const e = document.querySelector(s); if (!e) return null;
      const r = e.getBoundingClientRect(), top = scrollY + r.top, clear = innerHeight - 150;
      if (b === 'ifneeded' && r.top >= 75 && r.bottom <= clear) return null;
      return Math.max(0, b === 'start' ? top - 85 : top - Math.max(85, (clear - r.height) / 2)); }""", [sel, block])
    if y is not None:
        await scroll_to(y, ms)


async def hover(sel, ms=650):
    b = await page.locator(sel).first.bounding_box()
    await glide(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, ms)


async def click(sel, nth=0, pause=0.3):
    loc = page.locator(sel).nth(nth)
    await loc.wait_for(state="visible")
    await loc.evaluate("e => e.setAttribute('data-rec-target', '1')")
    await reveal("[data-rec-target]", "ifneeded")
    await loc.evaluate("e => e.removeAttribute('data-rec-target')")
    b = await loc.bounding_box()
    await glide(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    await asyncio.sleep(pause)
    await page.mouse.down()
    await asyncio.sleep(0.09)
    await page.mouse.up()


CALL_TASK = [None]


async def callout(t, hold=7.0):
    if CALL_TASK[0]:
        CALL_TASK[0].cancel()
        CALL_TASK[0] = None
    await page.evaluate("t => window.__call(t)", t)
    if t:
        async def later():
            await asyncio.sleep(hold)
            await page.evaluate("window.__call(null)")
        CALL_TASK[0] = asyncio.create_task(later())


def data_url(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()


# ---------------------------------------------------------------- shots ------------------------------------------------
async def a_home(s):
    await asyncio.sleep(1.0)
    await hover("a[href='#/pet/tompok']", 900)
    await asyncio.sleep(1.2)
    await scroll_to(460, 2600)
    await asyncio.sleep(0.6)
    await scroll_to(0, 1800)
    await hover("a[href='#/pet/tompok']", 500)


async def a_cost(s):
    await page.evaluate("([u, l, ms]) => window.__fig(u, l, ms)",
                        [data_url(FIG["cost_of_waiting"]), "From our Kaggle notebook · 14,993 PetFinder.my listings",
                         int((s["vo_end"] + TAIL) * 1000)])


async def a_pet(s):
    await page.evaluate("window.__figOff()")
    await asyncio.sleep(0.5)
    await click("a[href='#/pet/tompok']")
    await page.wait_for_selector("#cal")
    await asyncio.sleep(1.6)
    await reveal("table.items", "start", 1400)
    await asyncio.sleep(2.6)
    await reveal("#cal", "center", 1200)


async def a_checkout(s):
    for i in (0, 1, 2):
        await click("#cal button:not([disabled])", nth=i, pause=0.15)
        await asyncio.sleep(0.25)
    await click("#giveDays")
    await page.wait_for_selector("#pay")
    await asyncio.sleep(2.2)
    await click("#pay")
    await page.wait_for_selector("#done")
    await asyncio.sleep(2.0)
    await click("#done")
    await page.wait_for_selector("#cal")
    await reveal("#cal", "center", 900)


async def a_replay(s):
    await page.evaluate("([u, l, ms]) => window.__fig(u, l, ms)",
                        [data_url(FIG["sponsor_replay"]), "From our Kaggle notebook · replay with a pool of 10% of all care budgets",
                         int((s["vo_end"] + TAIL) * 1000)])


async def a_wizard(s):
    await page.evaluate("window.__figOff()")
    await asyncio.sleep(0.4)
    await click("a[href='#/new']")
    await page.wait_for_selector("#files")
    await asyncio.sleep(0.8)
    await hover("select[name=type]")
    await page.select_option("select[name=type]", "dog")
    await asyncio.sleep(0.5)
    await reveal(".drop", "start", 600)
    await hover(".drop")
    await page.set_input_files("#files", ["inputs/coklat_blurry.jpg", "inputs/coklat_good.jpg"])
    await page.wait_for_function("document.querySelectorAll('#thumbs .tips').length >= 2", timeout=120000)
    await reveal("#thumbs", "start", 900)
    await hover("#thumbs .card:not(.cover) .tips", 700)
    await asyncio.sleep(2.0)
    await hover("#thumbs .card.cover", 700)
    await asyncio.sleep(1.4)
    await click("input[name=name]")
    await page.keyboard.type("Coklat", delay=110)
    await click("input[name=fee]")
    await page.keyboard.press("Control+A")
    await page.keyboard.type("100", delay=110)
    await click("#form button[type=submit]")
    await page.wait_for_selector("#result h2", timeout=60000)
    await asyncio.sleep(0.3)
    await reveal("#result", "start", 1100)
    await asyncio.sleep(2.2)
    await reveal("#result ul.small", "center", 900)


async def a_trust(s):
    await reveal(".drop", "start", 1000)
    await hover(".drop")
    await page.set_input_files("#files", ["inputs/hitam.jpg"])
    await page.wait_for_function("document.querySelectorAll('#thumbs .tips').length === 1", timeout=120000)
    await asyncio.sleep(1.0)
    await click("#form button[type=submit]")
    await page.wait_for_function("/matches a photo/.test(document.getElementById('result').innerText)", timeout=60000)
    await reveal("#result .notice.bad", "center", 1300)
    await hover("#result .notice.bad", 600)
    await asyncio.sleep(2.5)
    await click("#publish")
    await asyncio.sleep(0.8)


async def a_admin(s):
    await click("a[href='#/admin']")
    await page.wait_for_selector("#attack")
    await asyncio.sleep(2.0)
    await click("#attack")
    await page.wait_for_selector("#attackOut .notice")
    txt = await page.inner_text("#attackOut")
    n = [int(x) for x in re.findall(r"(\d+) (?:charged|declined|blocked)", txt)]
    REPORT["attack"] = txt
    if len(n) == 3:
        await callout(f"20 card-testing attempts<br><span>{n[0]} charged · {n[1]} declined by the bank · {n[2]} blocked by our rules</span>")
        if n[0] != 1:
            REPORT["errors"].append(f"voice-over says one gets through, page says {n[0]}")
    await scroll_to(0, 900)
    await hover(".grid .card:nth-child(3)", 700)
    await asyncio.sleep(1.6)
    await reveal("#attackOut", "center", 900)


async def a_lang(s):
    await callout(None)
    await click("a[href='#/']")
    await page.wait_for_selector(".pet-card")
    await hover("#lang", 600)
    await page.select_option("#lang", "ms")
    await asyncio.sleep(1.7)
    await page.select_option("#lang", "zh")
    await asyncio.sleep(1.7)
    await page.select_option("#lang", "en")
    await asyncio.sleep(0.3)
    await callout(s["callout"])
    await click("a[href='#/costs']")
    await page.wait_for_selector("#cout .card")
    await hover("#cout .card", 700)
    await asyncio.sleep(2.5)


async def a_end(s):
    await callout(None)
    await page.evaluate("h => window.__end(h)", END_HTML)


ACTIONS = {"home": a_home, "cost": a_cost, "pet": a_pet, "checkout": a_checkout, "replay": a_replay, "wizard": a_wizard,
           "trust": a_trust, "admin": a_admin, "lang": a_lang, "end": a_end}


async def subtitles(s):
    for i, ln in enumerate(s["vo"]):
        await asyncio.sleep(max(0, s["t0"] + ln["start"] - time.time()))
        await page.evaluate("t => window.__sub(t)", ln["show"])
    await asyncio.sleep(max(0, s["t0"] + s["vo"][-1]["end"] + 0.25 - time.time()))
    await page.evaluate("window.__sub('')")


async def run_shot(s):
    s["t0"] = time.time()
    sub = asyncio.create_task(subtitles(s))
    if s.get("callout") and s["id"] not in ("lang",):
        await callout(s["callout"])
    try:
        await ACTIONS[s["id"]](s)
    except Exception as e:                       # keep recording; the report says what broke
        REPORT["errors"].append(f"{s['id']}: {e!r}"[:400])
        log("ERROR in", s["id"], repr(e)[:300])
    while time.time() < s["t0"] + s["vo_end"] + TAIL:
        await asyncio.sleep(0.03)
    await sub
    s["t1"] = time.time()
    if s["id"] not in ("end",):
        await callout(None)
    log(f"shot {s['id']}: {s['t1'] - s['t0']:.1f}s (voice {s['vo_end']:.1f}s)")


async def main():
    global page
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        args = ["--font-render-hinting=none", "--disable-features=Translate", "--force-device-scale-factor=1.5"]
        try:
            br = await pw.chromium.launch(channel="chromium", args=args)      # new headless: screencast at device pixels
        except Exception as e:
            log("channel chromium unavailable:", repr(e)[:200])
            br = await pw.chromium.launch(args=args)
        ctx = await br.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5,
                                   locale="en-GB", timezone_id="Asia/Kuala_Lumpur")
        await ctx.add_init_script(OVERLAY_JS)
        page = await ctx.new_page()
        page.set_default_timeout(60000)
        page.on("console", lambda m: m.type == "error" and log("console error:", m.text[:200]))
        page.on("pageerror", lambda e: log("page error:", str(e)[:200]))
        await page.goto(SITE, wait_until="networkidle")
        await page.evaluate("localStorage.clear(); localStorage.setItem('untilhome.lang', 'en')")
        await page.reload(wait_until="networkidle")
        # warm up: load the photo model once so the wizard shot does not wait for the 21 MB download
        await page.evaluate("location.hash = '#/new'")
        await page.wait_for_function("/ready/i.test(document.getElementById('mstatus')?.textContent || '')", timeout=180000)
        await page.evaluate("location.hash = '#/'")
        await page.wait_for_function("document.querySelectorAll('.pet-card').length >= 15")
        await page.evaluate("scrollTo(0, 0)")
        await page.mouse.move(*CUR)
        await asyncio.sleep(1.5)
        log("warm-up done; recording")

        frames = []
        cdp = await ctx.new_cdp_session(page)

        async def on_frame(p):
            now = time.time()
            ts = p.get("metadata", {}).get("timestamp") or now
            if abs(ts - now) > 2:
                ts = now
            fn = f"frames/{len(frames):06d}.jpg"
            with open(fn, "wb") as f:
                f.write(base64.b64decode(p["data"]))
            frames.append((ts, fn))
            try:
                await cdp.send("Page.screencastFrameAck", {"sessionId": p["sessionId"]})
            except Exception:
                pass

        cdp.on("Page.screencastFrame", lambda p: asyncio.ensure_future(on_frame(p)))
        await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 1920, "maxHeight": 1080,
                                                "everyNthFrame": 1})
        await asyncio.sleep(0.8)
        for s in SHOTS:
            await run_shot(s)
        await asyncio.sleep(0.3)
        await cdp.send("Page.stopScreencast")
        await asyncio.sleep(0.5)
        await br.close()
    return frames


frames = asyncio.run(main())
log(f"{len(frames)} screencast frames")

# ---------------------------------------------------------------- assemble ---------------------------------------------
frames.sort()
t_start, t_end = SHOTS[0]["t0"] - 0.4, SHOTS[-1]["t1"]
dur = t_end - t_start
n_out = int(dur * FPS)
audio = np.zeros(int(dur * SR) + SR, np.float32)
srt = []
for s in SHOTS:
    for ln in s["vo"]:
        i = int((s["t0"] + ln["start"] - t_start) * SR)
        y = ln["audio"][: max(0, len(audio) - i)]
        audio[i:i + len(y)] += y
        a0, a1 = s["t0"] + ln["start"] - t_start, s["t0"] + ln["end"] - t_start + 0.2
        srt.append((a0, a1, ln["show"]))
audio = audio[: int(dur * SR)]
audio *= 0.89 / max(1e-6, float(np.abs(audio).max()))
sf.write("vo.wav", audio, SR)


def stamp(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


with open("until_home_demo.srt", "w", encoding="utf-8") as f:
    for k, (a0, a1, txt) in enumerate(srt, 1):
        f.write(f"{k}\n{stamp(a0)} --> {stamp(a1)}\n{txt}\n\n")

cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
       "-i", "vo.wav",
       "-vf", f"scale=1920:1080:flags=lanczos,fade=t=in:st=0:d=0.5,fade=t=out:st={dur - 0.9:.2f}:d=0.9,format=yuv420p",
       "-af", f"afade=t=out:st={dur - 0.9:.2f}:d=0.9",
       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k",
       "-movflags", "+faststart", "-shortest", "until_home_demo.mp4"]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
j, cache = 0, (None, None)
picks = []
for k in range(n_out):
    t = t_start + k / FPS
    while j + 1 < len(frames) and frames[j + 1][0] <= t:
        j += 1
    if cache[0] != j:
        cache = (j, open(frames[j][1], "rb").read())
    proc.stdin.write(cache[1])
    picks.append(j)
proc.stdin.close()
assert proc.wait() == 0, "ffmpeg failed"
log("video written", round(os.path.getsize("until_home_demo.mp4") / 2 ** 20, 1), "MB")

# stills at the end of each shot, and a contact sheet every 3 s, for review
for s in SHOTS:
    k = min(n_out - 1, int((s["t1"] - 0.35 - t_start) * FPS))
    Image.open(frames[picks[k]][1]).convert("RGB").save(f"stills/{s['id']}.jpg", quality=88)
ks = list(range(0, n_out, 3 * FPS))
cols, tw, th = 6, 384, 216
sheet = Image.new("RGB", (cols * tw, ((len(ks) + cols - 1) // cols) * th), "white")
for i, k in enumerate(ks):
    sheet.paste(Image.open(frames[picks[k]][1]).convert("RGB").resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
sheet.save("contact_sheet.jpg", quality=85)

probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,codec_name",
                        "-of", "json", "until_home_demo.mp4"], capture_output=True, text=True).stdout
REPORT.update({"duration_s": round(dur, 2), "frames": len(frames), "ffprobe": json.loads(probe),
               "shots": [{"id": s["id"], "start": round(s["t0"] - t_start, 2), "length": round(s["t1"] - s["t0"], 2),
                          "voice": round(s["vo_end"] - LEAD, 2)} for s in SHOTS]})
json.dump(REPORT, open("report.json", "w"), indent=1)
log(json.dumps(REPORT)[:1500])
for d in ["frames", "inputs", "voices"]:
    subprocess.run(["rm", "-rf", d])
os.remove("vo.wav")
log("done")
