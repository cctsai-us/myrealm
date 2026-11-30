"""Automatic art check (owner 2026-11-26 "YOU MUST SET THE RULE"): ask the local Gemma (vision, through gpu_mgmt) the identity-lock
questions for one picture; prints PASS/FAIL per rule. Args: image_png rules_json(list of yes/no questions) [kind]"""
import base64, io, json, sys
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt
IMG, RULES = sys.argv[1], json.loads(open(sys.argv[2]).read()); KIND = sys.argv[3] if len(sys.argv) > 3 else "gemma"
im = Image.open(IMG).convert("RGBA"); bg = Image.new("RGBA", im.size, (150, 150, 150, 255)); bg.alpha_composite(im); b = io.BytesIO(); bg.convert("RGB").save(b, "JPEG", quality=90)
q = "Look at the picture and answer each question with only YES or NO, one per line, in order:\n" + "\n".join(f"{i+1}. {r}" for i, r in enumerate(RULES))
ans = gpu_mgmt.chat(KIND, [{"role": "user", "content": q, "images": [base64.b64encode(b.getvalue()).decode()]}], 600)
lines = [l.strip() for l in ans.splitlines() if l.strip()]
for i, r in enumerate(RULES):
    a = lines[i].upper() if i < len(lines) else "?"
    print(("PASS" if "YES" in a else "FAIL"), "|", r)
