#!/usr/bin/env python3
"""
tap-text.py — 截屏 → OCR 找文字 → 真实触控点击（cdtk-ui 之上的组合命令）

用法:
  python3 tap-text.py "无线局域网"            # 点含该文字的第一个匹配
  python3 tap-text.py "搜索" --index 2        # 点第 3 个匹配
  python3 tap-text.py "确定" --dry            # 只打印坐标，不点击
  python3 tap-text.py "登录" --shot /tmp/x.png --lang zh-Hans --min-conf 0.3
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CDTK_UI = os.path.join(HERE, "cdtk-ui.py")
TMP = "/tmp/cdtk-ui"


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def shot():
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, "hit.png")
    rc, out, err = run([sys.executable, CDTK_UI, "shot", path])
    if rc != 0:
        sys.exit("截图失败: " + err[:300])
    try:
        data = json.loads(out)
    except Exception:
        sys.exit("截图输出解析失败: " + out[:300])
    if not data.get("ok"):
        sys.exit("截图失败: " + str(data))
    return path, data["w"], data["h"]


def ocr(path, lang):
    rc, out, err = run(["apple-vision", "ocr", path, "--lang", lang, "--compact"])
    if rc != 0:
        sys.exit("OCR 失败: " + err[:300])
    try:
        return json.loads(out)["data"]["blocks"]
    except Exception:
        sys.exit("OCR 输出解析失败: " + out[:300])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--shake", action="store_true", help="点击后左右微抖, 提升命中")
    ap.add_argument("--min-conf", type=float, default=0.0)
    ap.add_argument("--lang", default="zh-Hans")
    ap.add_argument("--shot", default=None, help="复用已有截图, 不重新截屏")
    args = ap.parse_args()

    if args.shot and os.path.exists(args.shot):
        path = args.shot
        from PIL import Image
        w, h = Image.open(path).size
    else:
        path, w, h = shot()

    blocks = ocr(path, args.lang)
    key = args.text.lower()
    hits = [b for b in blocks
            if key in (b.get("text") or "").lower() and b.get("confidence", 0) >= args.min_conf]
    if not hits:
        print(json.dumps({"ok": False, "err": "未找到文字: " + args.text,
                          "seen": [b.get("text") for b in blocks][:20]}, ensure_ascii=False))
        return 1

    # bbox 为归一化 [x, y, w, h], 原点在左下
    def center(b):
        x, y, bw, bh = b["bbox"]
        return int(round((x + bw / 2) * w)), int(round((1 - (y + bh / 2)) * h))

    hits.sort(key=lambda b: (-b.get("confidence", 0), -b["bbox"][1]))
    idx = min(args.index, len(hits) - 1)
    b = hits[idx]
    px, py = center(b)
    res = {"ok": True, "text": b["text"], "px": px, "py": py,
           "candidates": [h["text"] for h in hits], "shot": path}

    if args.dry:
        print(json.dumps(res, ensure_ascii=False))
        return 0

    rc, out, err = run([sys.executable, CDTK_UI, "tap", str(px), str(py)])
    res["tap"] = json.loads(out) if out.strip().startswith("{") else out
    if args.shake and res.get("tap", {}).get("ok"):
        run([sys.executable, CDTK_UI, "tap", str(px + 3), str(py)])
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
