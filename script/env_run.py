"""把設定檔當純文字讀（owner 2026-11-13：參數就是檔案裡的文字，不交給 bash 解讀）。yoii、0050 同一支。          # 做什麼
每行 名稱=值；值照字取（$ 就是 $），去掉頭尾一對引號和行尾說明（空白加 #），只有 ${名稱} 換成前面欄位的值。      # 怎麼讀
  python script/env_run.py <設定檔> <指令> [參數...]   用這些值執行指令（服務、部署的每一步）                       # 用法 1
  python script/env_run.py <設定檔> --export          印出 export 名稱='值'，給 bash 腳本 eval（值都用單引號，照字）  # 用法 2
"""
import os                                                                              # 環境變數、執行指令
import re                                                                              # 比對每一行、${名稱}
import shlex                                                                           # 給 bash 的安全引號
import sys                                                                             # 參數、結束

LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")                                          # 名稱=值（# 開頭的註解行不算）
REF = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")                                            # ${名稱}：唯一會被替換的寫法


def read(path: str) -> dict:                                                           # 設定檔 -> {名稱: 值}
    out = {}                                                                           # 依檔案順序
    with open(path, encoding="utf-8") as f:                                            # 純文字
        for line in f.read().splitlines():                                             # 一行一行
            m = LINE.match(line)                                                       # 是 名稱=值 嗎
            if not m:                                                                  # 註解、空行、分區標題
                continue
            v = re.split(r"\s+#", m.group(2), maxsplit=1)[0].strip()                   # 去掉行尾說明（空白後的 #）
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":                        # 頭尾一對引號
                v = v[1:-1]                                                            # 去掉引號，裡面照字
            out[m.group(1)] = REF.sub(lambda r: out.get(r.group(1), ""), v)            # 只換 ${名稱}（前面的欄位）
    return out


def main() -> None:
    if len(sys.argv) < 3:                                                              # 少了參數
        sys.exit(__doc__)
    vals = read(sys.argv[1])                                                           # 讀設定檔
    if sys.argv[2] == "--export":                                                      # 給 bash 腳本用
        for k, v in vals.items():
            print(f"export {k}={shlex.quote(v)}")                                      # 單引號：bash 照字讀，不展開 $
        return
    os.execvpe(sys.argv[2], sys.argv[2:], {**os.environ, **vals})                      # 用這些值執行指令（取代這個程序）


if __name__ == "__main__":
    try:
        main()
    except OSError as x:                                                               # 檔案讀不到、指令不存在
        sys.exit(f"env_run: {type(x).__name__}")                                       # 只印錯誤類型，不印任何值
