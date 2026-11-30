"""Set one secret in an env file without showing it: asks for the value (hidden), replaces the NAME= line (or appends it).
Usage: python3 script/set_env_key.py envs/.env.dev MESHY_API_KEY
Prints only the name and whether it was replaced or added; never the value. Keeps every other line as it is."""
import getpass                                                       # hidden input
import os                                                            # file mode, atomic replace
import re                                                            # the NAME= line
import sys                                                           # args
from pathlib import Path                                             # the env file

if len(sys.argv) != 3 or not re.fullmatch(r"[A-Z][A-Z0-9_]*", sys.argv[2]):
    sys.exit("用法：python3 script/set_env_key.py <env 檔> <參數名稱，大寫英數與底線>")
path, name = Path(sys.argv[1]), sys.argv[2]                          # e.g. envs/.env.dev, MESHY_API_KEY
if not path.is_file():
    sys.exit(f"找不到 {path}")
value = getpass.getpass(f"{name}（輸入時不會顯示）：").strip()       # never echoed
if not value or "\n" in value:
    sys.exit("沒有輸入，沒有改任何東西")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)   # the file as it is
pat = re.compile(rf"^\s*{name}\s*=")                                  # the line to replace
hit = False
for i, line in enumerate(lines):
    if pat.match(line):
        lines[i], hit = f"{name}={value}\n", True                    # replaced in place
if not hit:
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    lines.append(f"{name}={value}\n")                                # added at the end
tmp = path.with_name(path.name + ".tmp")                             # write next to it, then swap
tmp.write_text("".join(lines), encoding="utf-8")
os.chmod(tmp, path.stat().st_mode)                                   # same permissions as before
os.replace(tmp, path)                                                # atomic
print(f"{name}：已{'更新' if hit else '新增'}（值未顯示）")
