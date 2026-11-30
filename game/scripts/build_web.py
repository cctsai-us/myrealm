"""Web build for the LINE MINI App (owner 11-29: faster start). Runs `expo export --platform web`, then improves the
page Expo writes (dist/index.html) so the player sees something at once and the slow steps start in parallel:
  1. a splash inside #root (MyM8 + spinner), shown before any JavaScript runs; React replaces it when the app mounts;
  2. the LIFF SDK starts loading at the same time as the app bundle (the app reuses window.liff);
  3. early connections to LINE's CDN and the media CDN (pictures redirect there).
Usage: python3 scripts/build_web.py [--out ../web/apps/maid/public/zh-TW/app]"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]                           # game/
OUT = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE.parent / "web/apps/maid/public/zh-TW/app"
SDK = "https://static.line-scdn.net/liff/edge/2/sdk.js"
MEDIA = "https://mymaid-media-dev1.yoii.ai"                          # where /api/v1/assets/{id} redirects (dev)

HEAD = f"""    <link rel="preconnect" href="https://static.line-scdn.net" crossorigin />
    <link rel="preconnect" href="{MEDIA}" crossorigin />
    <script src="{SDK}" async></script>
    <style>
      #splash {{ position: fixed; inset: 0; background: #0f1016; display: flex; flex-direction: column; align-items: center; justify-content: center; }}
      #splash b {{ font: 900 30px system-ui, sans-serif; color: #ffe066; letter-spacing: 2px; -webkit-text-stroke: 2px #5a2a00; paint-order: stroke; }}
      #splash i {{ margin-top: 16px; width: 28px; height: 28px; border: 3px solid #ffe06655; border-top-color: #ffe066; border-radius: 50%; animation: s 0.8s linear infinite; }}
      @keyframes s {{ to {{ transform: rotate(360deg); }} }}
    </style>
"""

subprocess.run(["npx", "expo", "export", "--platform", "web"], cwd=HERE, check=True)   # the normal build
page = HERE / "dist" / "index.html"
html = page.read_text(encoding="utf-8")
html = html.replace('<html lang="en">', '<html lang="zh-Hant">', 1)
html = html.replace("  </head>", HEAD + "  </head>", 1)
html = re.sub(r'<div id="root"></div>', '<div id="root"><div id="splash"><b>MyM8</b><i></i></div></div>', html, count=1)
page.write_text(html, encoding="utf-8")
if OUT.exists():
    shutil.rmtree(OUT)                                               # the previous build
shutil.copytree(HERE / "dist", OUT)
print("built →", OUT)
