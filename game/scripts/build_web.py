"""Web build for the LINE MINI App (owner 11-29: faster start). Runs `expo export --platform web`, then improves the
page Expo writes (dist/index.html) so the player sees something at once and the slow steps start in parallel:
  1. a splash inside #root (MyM8 + spinner), shown before any JavaScript runs; React replaces it when the app mounts;
  2. the LIFF SDK starts loading at the same time as the app bundle (the app reuses window.liff);
  3. early connections to LINE's CDN and the media CDN (pictures redirect there).
Usage: python3 scripts/build_web.py [--out ../web/apps/maid/public/zh-TW/app]"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]                           # game/
OUT = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE.parent / "web/apps/maid/public/zh-TW/app"
SDK = "https://static.line-scdn.net/liff/edge/2/sdk.js"
MEDIA = (os.getenv("MEDIA_PUBLIC_URL") or "").split(" #")[0].strip().rstrip("/")   # media CDN of this environment (.env.dev / .env.qa via env_run); "" = no preconnect
MEDIA_LINK = f'    <link rel="preconnect" href="{MEDIA}" crossorigin />\n' if MEDIA else ""   # only when the build knows its media domain

HEAD = f"""    <link rel="preconnect" href="https://static.line-scdn.net" crossorigin />
{MEDIA_LINK}    <script src="{SDK}" async></script>
    <style>
      #splash {{ position: fixed; inset: 0; background: #0f1016; display: flex; flex-direction: column; align-items: center; justify-content: center; }}
      #splash b {{ font: 900 30px system-ui, sans-serif; color: #ffe066; letter-spacing: 2px; -webkit-text-stroke: 2px #5a2a00; paint-order: stroke; }}
      #splash i {{ margin-top: 16px; width: 28px; height: 28px; border: 3px solid #ffe06655; border-top-color: #ffe066; border-radius: 50%; animation: s 0.8s linear infinite; }}
      @keyframes s {{ to {{ transform: rotate(360deg); }} }}
      html, body, #root {{ height: 100dvh; }}   /* owner 12-02: iPhone LINE — the visible screen, not the shorter 100% (overlays reached short of the bottom) */
      html, body, #root {{ touch-action: pan-x pan-y; }}   /* owner 12-02: iPhone ignores user-scalable=no: allow scrolling only, no pinch or double-tap zoom */
    </style>
    <script>
      ['gesturestart', 'gesturechange'].forEach(function (t) {{        // iPhone pinch events: cancel them (owner 12-02)
        document.addEventListener(t, function (e) {{ e.preventDefault(); }}, {{ passive: false }});
      }});
      document.addEventListener('touchmove', function (e) {{           // any 2-finger move: no zoom
        if (e.touches.length > 1) e.preventDefault();
      }}, {{ passive: false }});
    </script>
"""

subprocess.run(["npx", "expo", "export", "--platform", "web"], cwd=HERE, check=True)   # the normal build
page = HERE / "dist" / "index.html"
html = page.read_text(encoding="utf-8")
html = html.replace('<html lang="en">', '<html lang="zh-Hant">', 1)
html = re.sub(r'<meta name="viewport"[^>]*>',                        # owner 12-02: no pinch zoom in LINE
              '<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover" />',
              html, count=1)                                         # Android LINE honours user-scalable=no
html = html.replace("  </head>", HEAD + "  </head>", 1)
html = re.sub(r'<div id="root"></div>', '<div id="root"><div id="splash"><b>MyM8</b><i></i></div></div>', html, count=1)
page.write_text(html, encoding="utf-8")
if OUT.exists():
    shutil.rmtree(OUT)                                               # the previous build
shutil.copytree(HERE / "dist", OUT)
print("built →", OUT)
