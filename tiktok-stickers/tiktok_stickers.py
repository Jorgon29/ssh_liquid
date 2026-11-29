"""
TikTok -> WhatsApp sticker helper.

  python tiktok_stickers.py grab              Open TikTok, Alt+click stickers to save them
  python tiktok_stickers.py grab --all        Save every webp sticker the chat page loads
  python tiktok_stickers.py convert FILES...  Convert .webp/.gif/.png files you already have

Converted stickers go into pack folders (max 30 per pack, animated and static
kept separate, as WhatsApp requires) inside the output folder. Point Syncthing
at that folder to get them on your phone automatically.

Setup (once):
  pip install playwright pillow
  python -m playwright install chromium
"""

import argparse
import asyncio
import base64
import hashlib
import io
import sys
from pathlib import Path

from PIL import Image, ImageSequence

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "WhatsApp Stickers"
ORIGINALS = HERE / "originals"
PROFILE = HERE / ".browser-profile"
SEEN_FILE = HERE / ".seen"

SIZE = 512
MAX_ANIMATED = 500 * 1024
MAX_STATIC = 100 * 1024
PACK_LIMIT = 30


# ----------------------------------------------------------------- conversion

def fit(frame: Image.Image) -> Image.Image:
    """Scale to fit 512x512 and center on a transparent square."""
    frame = frame.convert("RGBA")
    w, h = frame.size
    scale = SIZE / max(w, h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    frame = frame.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(frame, ((SIZE - nw) // 2, (SIZE - nh) // 2))
    return canvas


def encode_animated(frames, durations) -> bytes:
    # Try lowering quality first, then dropping frames, until it fits 500 KB.
    for step in (1, 2, 3, 4):
        fr = frames[::step]
        du = [max(8, sum(durations[i:i + step])) for i in range(0, len(frames), step)]
        for q in (80, 65, 50, 35, 20):
            buf = io.BytesIO()
            fr[0].save(buf, "WEBP", save_all=True, append_images=fr[1:],
                       duration=du, loop=0, quality=q, method=4)
            if buf.tell() <= MAX_ANIMATED:
                return buf.getvalue()
    raise ValueError("couldn't get animated sticker under 500 KB")


def encode_static(img) -> bytes:
    for q in (90, 75, 60, 45, 30, 15):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=q, method=6)
        if buf.tell() <= MAX_STATIC:
            return buf.getvalue()
    raise ValueError("couldn't get static sticker under 100 KB")


def convert_bytes(data: bytes):
    """Returns (webp_bytes, is_animated)."""
    im = Image.open(io.BytesIO(data))
    if getattr(im, "n_frames", 1) > 1:
        frames, durations = [], []
        for f in ImageSequence.Iterator(im):
            frames.append(fit(f))
            durations.append(f.info.get("duration", im.info.get("duration", 100)) or 100)
        total = sum(durations)
        if total > 10_000:
            print(f"   ! animation is {total / 1000:.1f}s; WhatsApp may reject stickers over 10s")
        return encode_animated(frames, durations), True
    return encode_static(fit(im)), False


def pack_dir(out: Path, kind: str) -> Path:
    """Latest pack of this kind with room left, or a new one."""
    existing = sorted(p for p in out.glob(f"{kind}_*") if p.is_dir())
    if existing and len(list(existing[-1].glob("*.webp"))) < PACK_LIMIT:
        return existing[-1]
    d = out / f"{kind}_{len(existing) + 1:02d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_seen() -> set:
    return set(SEEN_FILE.read_text().split()) if SEEN_FILE.exists() else set()


def process(data: bytes, out: Path, seen: set, ext: str = "webp") -> str:
    digest = hashlib.sha1(data).hexdigest()[:16]
    if digest in seen:
        print("  already saved, skipping")
        return "Already saved"
    ORIGINALS.mkdir(parents=True, exist_ok=True)
    (ORIGINALS / f"{digest}.{ext}").write_bytes(data)
    webp, animated = convert_bytes(data)
    kind = "animated" if animated else "static"
    dest = pack_dir(out, kind) / f"{digest}.webp"
    dest.write_bytes(webp)
    seen.add(digest)
    with SEEN_FILE.open("a") as f:
        f.write(digest + "\n")
    msg = f"Saved {kind} sticker -> {dest.parent.name}/{dest.name} ({len(webp) // 1024} KB)"
    print("  " + msg)
    return msg


# ----------------------------------------------------------------- browser

PAGE_JS = r"""
(() => {
  if (window.__stkInit) return;
  window.__stkInit = true;

  function findImageUrl(x, y) {
    for (const el of document.elementsFromPoint(x, y)) {
      if (el.tagName === 'IMG' && (el.currentSrc || el.src)) return el.currentSrc || el.src;
      const bg = getComputedStyle(el).backgroundImage;
      const m = bg && bg.match(/url\(["']?(.*?)["']?\)/);
      if (m) return m[1];
    }
    return null;
  }

  async function toB64(url) {
    const blob = await (await fetch(url)).blob();
    return await new Promise(res => {
      const fr = new FileReader();
      fr.onload = () => res(fr.result.split(',')[1]);
      fr.readAsDataURL(blob);
    });
  }

  function toast(msg, ok) {
    const t = document.createElement('div');
    t.textContent = msg;
    t.style.cssText = 'position:fixed;bottom:24px;left:50%;transform:translateX(-50%);' +
      'z-index:2147483647;padding:10px 16px;border-radius:8px;font:14px sans-serif;color:#fff;' +
      'background:' + (ok ? '#1a7f37' : '#b42318') + ';box-shadow:0 4px 12px rgba(0,0,0,.3)';
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 2500);
  }

  document.addEventListener('click', async (e) => {
    if (!e.altKey) return;
    e.preventDefault();
    e.stopPropagation();
    const url = findImageUrl(e.clientX, e.clientY);
    if (!url) { toast('No image under the cursor', false); return; }
    let b64 = null;
    if (url.startsWith('blob:') || url.startsWith('data:')) {
      try { b64 = await toB64(url); } catch (err) {}
    }
    try {
      const res = await window.__saveSticker(url, b64);
      toast(res, !res.startsWith('Error'));
    } catch (err) {
      toast('Error: ' + err, false);
    }
  }, true);
})();
"""


async def grab(out: Path, grab_all: bool, browser: str, url: str):
    from playwright.async_api import async_playwright

    seen = load_seen()
    responses = {}  # url -> Response, so we can reuse bytes the page already downloaded

    async with async_playwright() as p:
        kwargs = dict(user_data_dir=str(PROFILE), headless=False, no_viewport=True,
                      args=["--disable-blink-features=AutomationControlled", "--start-maximized"])
        try:
            ctx = await p.chromium.launch_persistent_context(
                channel="chrome" if browser == "chrome" else None, **kwargs)
        except Exception:
            if browser != "chrome":
                raise
            print("Chrome not found, using Playwright's Chromium instead.")
            ctx = await p.chromium.launch_persistent_context(**kwargs)

        async def get_bytes(url: str) -> bytes:
            resp = responses.get(url)
            if resp:
                try:
                    return await resp.body()
                except Exception:
                    pass
            r = await ctx.request.get(url)
            if not r.ok:
                raise RuntimeError(f"download failed ({r.status})")
            return await r.body()

        async def save_sticker(source, url, b64):
            try:
                data = base64.b64decode(b64) if b64 else await get_bytes(url)
                return process(data, out, seen)
            except Exception as e:
                print(f"  ! {e}")
                return f"Error: {e}"

        async def on_response(resp):
            ctype = resp.headers.get("content-type", "")
            if not ctype.startswith("image/"):
                return
            responses[resp.url] = resp
            if len(responses) > 3000:
                responses.pop(next(iter(responses)))
            if grab_all and "webp" in ctype and "/messages" in resp.frame.page.url:
                try:
                    process(await resp.body(), out, seen)
                except Exception as e:
                    print(f"  ! skipped {resp.url[:80]}: {e}")

        await ctx.expose_binding("__saveSticker", save_sticker)
        await ctx.add_init_script(PAGE_JS)
        ctx.on("response", lambda r: asyncio.ensure_future(on_response(r)))

        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto(url)

        print(f"\nSaving stickers to: {out}")
        if grab_all:
            print("Grab-all mode: every webp loaded on the messages page gets saved.")
        print("Alt+click any sticker to save it. Close the browser window when done.\n")

        closed = asyncio.Event()
        ctx.on("close", lambda: closed.set())
        await closed.wait()


# ----------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="TikTok -> WhatsApp stickers")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder (sync this to your phone)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grab", help="open TikTok and capture stickers")
    g.add_argument("--all", action="store_true", help="save every webp loaded in the messages page")
    g.add_argument("--browser", choices=["chrome", "chromium"], default="chrome")
    g.add_argument("--url", default="https://www.tiktok.com/messages", help=argparse.SUPPRESS)
    c = sub.add_parser("convert", help="convert image files you already downloaded")
    c.add_argument("files", nargs="+", type=Path)
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    if args.cmd == "grab":
        asyncio.run(grab(args.out, args.all, args.browser, args.url))
    else:
        seen = load_seen()
        files = []
        for f in args.files:
            files += sorted(x for x in f.iterdir() if x.suffix.lower() in (".webp", ".gif", ".png")) if f.is_dir() else [f]
        for f in files:
            print(f.name)
            try:
                process(f.read_bytes(), args.out, seen, f.suffix.lstrip(".").lower())
            except Exception as e:
                print(f"  ! {e}")

    print("\nPacks:")
    for d in sorted(x for x in args.out.iterdir() if x.is_dir()):
        n = len(list(d.glob("*.webp")))
        note = "  (needs at least 3 for WhatsApp)" if n < 3 else ""
        print(f"  {d.name}: {n} stickers{note}")


if __name__ == "__main__":
    sys.exit(main())
