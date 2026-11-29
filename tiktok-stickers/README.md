# TikTok → WhatsApp stickers

Grab stickers from TikTok chats on your PC and get them into WhatsApp on your
Android phone, with no DevTools, no GIF conversion and no Sticker.ly.

**How it works:** a browser opens on TikTok messages. You Alt+click the stickers
you want, and the script converts them to WhatsApp's sticker format and sorts
them into packs. Syncthing copies the packs to your phone, where Personal
Stickers for WhatsApp adds them to WhatsApp.

## One-time setup

### On your PC (Windows)

1. Install Python from [python.org](https://www.python.org/downloads/). During
   the install, tick **"Add Python to PATH"**.
2. Download this folder (`tiktok_stickers.py` and `Grab stickers.bat`) and keep
   both files together, for example in `Documents\tiktok-stickers`.
3. Open a terminal (PowerShell) and run:

   ```bash
   pip install playwright pillow
   ```

   ```bash
   python -m playwright install chromium
   ```

4. Install Syncthing. The easiest version for Windows is
   [SyncTrayzor](https://github.com/canton7/SyncTrayzor), or get Syncthing from
   [syncthing.net](https://syncthing.net/).

### On your phone (Android)

1. From the Play Store, install **Syncthing-Fork** and **Personal Stickers for
   WhatsApp**.
2. Pair the phone with your PC in Syncthing.
3. Share the `WhatsApp Stickers` folder with the phone. The script creates this
   folder next to itself the first time it runs.
4. In Personal Stickers, add the synced folder and follow the app's prompts.

## Each time you want stickers

1. Double-click **`Grab stickers.bat`**. A browser opens on TikTok messages.
   The first time, log in; QR-code login from the TikTok app is easiest. It
   stays logged in after that.
2. Open a chat and **Alt+click any sticker**. A green popup confirms it was
   saved.
3. Close the browser when you're done. The terminal lists your packs.
4. On your phone, open Personal Stickers and tap **Add to WhatsApp** on the pack.

## What the script does with each sticker

- Resizes it to 512×512 and centers it on a transparent square.
- Keeps animated stickers animated. If one is over 500 KB, it lowers the
  quality, then drops frames, until it fits.
- Keeps static stickers under 100 KB.
- Sorts stickers into packs of up to 30: `animated_01`, `static_01`, and so on.
  WhatsApp doesn't allow animated and static stickers in the same pack.
- Skips any sticker you've already saved.
- Warns you when a pack has fewer than 3 stickers, the minimum WhatsApp
  accepts.
- Warns you when an animation is longer than 10 seconds, since WhatsApp may
  reject it.

## Other commands

```bash
python tiktok_stickers.py grab --all
```

Saves every webp the messages page loads, with no clicking. It may also catch
things like profile pictures, so use it only if Alt+click doesn't work.

```bash
python tiktok_stickers.py convert "C:\path\to\folder"
```

Converts `.webp`, `.gif` or `.png` files you already downloaded the old way.

```bash
python tiktok_stickers.py --out "D:\Sync\Stickers" grab
```

Saves the packs somewhere other than the default `WhatsApp Stickers` folder.

```bash
python tiktok_stickers.py grab --browser chromium
```

Uses Playwright's own Chromium instead of your installed Chrome. By default the
script uses Chrome when it's installed and falls back to Chromium otherwise.

## Files the script creates

Git ignores all of these.

| Path | What it is |
| --- | --- |
| `WhatsApp Stickers/` | Converted sticker packs. Sync this folder to your phone. |
| `originals/` | The original files as downloaded from TikTok. |
| `.browser-profile/` | Browser profile that keeps you logged in to TikTok. |
| `.seen` | List of stickers already saved, used to skip duplicates. |

## Troubleshooting

- **"No image under the cursor":** TikTok may draw that sticker differently.
  Try `grab --all`, or report it as a bug.
- **`python` is not recognized:** reinstall Python with "Add Python to PATH"
  ticked.
- **A sticker doesn't show up in WhatsApp:** check that its pack has at least 3
  stickers.
