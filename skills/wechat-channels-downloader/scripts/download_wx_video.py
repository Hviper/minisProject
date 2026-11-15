#!/usr/bin/env python3
"""微信视频号视频下载器 (WeChat Channels downloader) for Minis/iSH.

通道1（默认，免登录）: v.mtotech.com 第三方解析接口
    POST https://v.mtotech.com/api/resolve {"url":..., "quality":"h264"}
    返回带签名的 finder.video.qq.com 短时效直链，立即下载。

通道2（进阶，需元宝 Cookie）: 腾讯元宝官方解析接口
    先拿 channels.weixin.qq.com/finder-preview 的预览 token/eid（元宝返回），
    再调 finder-preview get_feed_info（此步无需登录）拿真实 mediaUrl。

用法:
    python3 download_wx_video.py "https://weixin.qq.com/sph/XXXX" [-o out.mp4]
    python3 download_wx_video.py XXXX --quality h265 --info   # 只解析看信息
仅下载用户有权限保存的公开分享内容。
"""
from __future__ import annotations

import argparse
import json
import re
import ssl
import sys
import urllib.request
from pathlib import Path

MTOTECH = "https://v.mtotech.com/api/resolve"
SHARE_RE = re.compile(r"(?:https?://weixin\.qq\.com/sph/)?([A-Za-z0-9_-]{5,40})/?$")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36")


def ctx() -> ssl.SSLContext:
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def http_json(url: str, payload: dict | None = None, headers: dict | None = None,
              timeout: int = 60) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                 headers={"User-Agent": UA, **(headers or {})})
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout, context=ctx()) as r:
        return json.loads(r.read().decode())


def download(url: str, out: Path, timeout: int = 300) -> Path:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": "https://channels.weixin.qq.com/"})
    tmp = out.with_suffix(out.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout, context=ctx()) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)
    tmp.rename(out)
    # MP4 容器粗校验: ftyp box
    with open(out, "rb") as f:
        if f.read(12)[4:8] != b"ftyp":
            raise RuntimeError("下载内容不是 MP4（可能是过期签名链接，重试解析）")
    return out


def resolve_mtotech(share_url: str, quality: str) -> dict:
    d = http_json(MTOTECH, {"url": share_url, "quality": quality})
    if not d.get("ok"):
        raise RuntimeError(f"解析失败: {d}")
    data = d["data"]
    media = data.get(f"{quality}_url") or data.get("h264_url") or data.get("h265_url")
    if not media:
        raise RuntimeError("返回中没有可用的视频直链")
    return {"author": data.get("author", ""), "desc": data.get("description", ""),
            "cover": data.get("cover_url", ""), "media_url": media,
            "media_type": data.get("media_type")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("link", help="分享链接 https://weixin.qq.com/sph/XXX 或短 id")
    ap.add_argument("-o", "--output", type=Path, default=None)
    ap.add_argument("--quality", choices=("h264", "h265"), default="h264")
    ap.add_argument("--info", action="store_true", help="仅解析，打印元信息不下载")
    a = ap.parse_args()

    m = SHARE_RE.fullmatch(a.link.strip())
    if not m:
        print("仅支持公开分享链接 https://weixin.qq.com/sph/<id>", file=sys.stderr)
        return 2
    vid = m.group(1)
    share_url = f"https://weixin.qq.com/sph/{vid}"
    out = a.output or Path(f"wx_video_{vid}.mp4")

    try:
        meta = resolve_mtotech(share_url, a.quality)
    except Exception as e:
        print(f"[通道1 mtotech] 失败: {e}", file=sys.stderr)
        return 1

    print(f"作者: {meta['author']}\n描述: {meta['desc'][:80]}")
    if a.info:
        print(f"直链(短时效): {meta['media_url'][:120]}...")
        return 0

    p = download(meta["media_url"], out)
    print(f"已保存: {p} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
