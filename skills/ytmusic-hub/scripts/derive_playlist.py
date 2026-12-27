#!/usr/bin/env python3
"""
收藏派生歌单（YouTube Music 版）

思路：拿 20 首种子歌 → 用每首的 "radio"（watch playlist）扩散同风格曲目
→ 去重 / 排除种子 / 每位艺人限量 → 建歌单。

用法:
  # 1) 从你的 Liked Music 取种子（如果资料库为空会报错）
  python3 derive_playlist.py --source liked --seed-limit 20 --target 100 --dry-run

  # 2) 手动给种子（歌名 或 歌名 - 艺人）
  python3 derive_playlist.py --seed "IVE - After LIKE" --seed "NewJeans Ditto" \
        --target 100 --dry-run

  # 3) 确认没问题后去掉 --dry-run 真正建歌单
  python3 derive_playlist.py --source liked --target 100 --title "收藏衍生 100"
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

sys.path.insert(0, "/var/minis/skills/ytmusic-hub/scripts")
from ytmusic_client import get_client


def artist_names(track: dict) -> list[str]:
    out = []
    for a in track.get("artists") or []:
        if isinstance(a, dict) and a.get("name"):
            out.append(a["name"].strip())
    return out


OFFICIAL = "MUSIC_VIDEO_TYPE_ATV"   # 官方发行音源；UGC 多为翻唱/搬运


def is_official(track: dict) -> bool:
    return track.get("videoType") == OFFICIAL


def resolve_seed(yt, text: str) -> dict | None:
    """把 '歌名' 或 '歌名 - 艺人' 解析成一首歌，优先官方音源且艺人名匹配。"""
    try:
        hits = yt.search(text, filter="songs", limit=10)
    except Exception:
        return None
    if not hits:
        return None
    words = [w for w in text.replace("-", " ").split() if w]
    official = [h for h in hits if h.get("videoId") and is_official(h)]
    pool = official or [h for h in hits if h.get("videoId")]
    for h in pool:
        names = " ".join(artist_names(h)).lower()
        if any(w.lower() in names or w.lower() in (h.get("title") or "").lower() for w in words):
            return h
    return pool[0] if pool else None


def collect_seeds(yt, args) -> list[dict]:
    seeds: list[dict] = []
    if args.source == "liked":
        liked = yt.get_liked_songs(limit=args.seed_limit)
        seeds = [t for t in (liked.get("tracks") or []) if t.get("videoId")]
        if not seeds:
            sys.exit("❌ 你的 Liked Music 是空的（trackCount=0）。"
                     "先在 YT Music 里点几首喜欢，或用 --seed 手动给种子。")
    else:
        for s in args.seed:
            t = resolve_seed(yt, s)
            if t:
                seeds.append(t)
            else:
                print(f"  ⚠️ 搜不到种子：{s}", file=sys.stderr)
        if not seeds:
            sys.exit("❌ 没有可用的种子歌曲")
    return seeds[: args.seed_limit]


def expand(yt, seeds: list[dict], target: int, per_artist: int,
           radio_limit: int = 30) -> tuple[list[dict], list[dict]]:
    """先给每首种子各取一份 radio 候选，再轮转（round-robin）挑歌，
    保证不同风格在歌单里都有位置，而不是被前几首种子吃满。"""
    seed_ids = {s["videoId"] for s in seeds}
    seen = set(seed_ids)
    artist_used: Counter = Counter()
    picked: list[dict] = []

    # 1) 逐首种子收集候选（保持顺序，先不过滤重复）
    pools: list[tuple[dict, list[dict]]] = []
    for s in seeds:
        try:
            radio = yt.get_watch_playlist(videoId=s["videoId"], limit=radio_limit)
        except Exception:
            pools.append((s, []))
            continue
        cands = []
        for t in radio.get("tracks") or []:
            vid = t.get("videoId")
            if not vid or vid in seed_ids or not is_official(t):
                continue
            names = artist_names(t)
            cands.append({
                "videoId": vid,
                "title": t.get("title"),
                "artists": names,
                "album": (t.get("album") or {}).get("name") if isinstance(t.get("album"), dict) else None,
                "from_seed": s.get("title"),
                "_main": names[0] if names else "未知",
            })
        pools.append((s, cands))

    # 2) 轮转挑选
    idx = [0] * len(pools)
    progress = True
    while len(picked) < target and progress:
        progress = False
        for i, (s, cands) in enumerate(pools):
            if len(picked) >= target:
                break
            while idx[i] < len(cands):
                c = cands[idx[i]]
                idx[i] += 1
                if c["videoId"] in seen:
                    continue
                if artist_used[c["_main"]] >= per_artist:
                    continue
                seen.add(c["videoId"])
                artist_used[c["_main"]] += 1
                track = {k: v for k, v in c.items() if not k.startswith("_")}
                picked.append(track)
                progress = True
                break

    per_seed = []
    cnt = Counter(p["from_seed"] for p in picked)
    for s in seeds:
        per_seed.append({"seed": s.get("title"), "added": cnt.get(s.get("title"), 0)})
    return picked, per_seed


def main() -> int:
    ap = argparse.ArgumentParser(description="按收藏风格派生歌单（YouTube Music）")
    ap.add_argument("--source", choices=["liked", "seed"], default="liked")
    ap.add_argument("--seed", action="append", default=[], help="手动种子，可重复")
    ap.add_argument("--seed-limit", type=int, default=20)
    ap.add_argument("--target", type=int, default=100)
    ap.add_argument("--per-artist", type=int, default=2, help="每位艺人最多几首（默认 2）")
    ap.add_argument("--title", default="收藏衍生 100")
    ap.add_argument("--desc", default="由 Minis 按你的收藏风格衍生")
    ap.add_argument("--privacy", default="PRIVATE", choices=["PRIVATE", "PUBLIC", "UNLISTED"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    yt = get_client()

    print("① 取种子…")
    seeds = collect_seeds(yt, args)
    print(f"   种子 {len(seeds)} 首")

    print("② 扩散同风格曲目…")
    picked, per_seed = expand(yt, seeds, args.target, args.per_artist)
    print(f"   得到 {len(picked)} 首")

    styles = Counter()
    for s in seeds:
        for n in artist_names(s):
            styles[n] += 1

    result = {
        "title": args.title,
        "seeds": [{"title": s.get("title"), "artists": artist_names(s)} for s in seeds],
        "count": len(picked),
        "tracks": picked,
        "per_seed": per_seed,
    }

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    print("\n风格来源（种子艺人）：" + "、".join(n for n, _ in styles.most_common(10)))
    print("\n曲目预览：")
    for i, t in enumerate(picked[:30], 1):
        print(f"  {i:>3}. {t['title']} — {'、'.join(t['artists'])}")

    if args.dry_run:
        print("\n（--dry-run：未写入歌单）")
        return 0

    if not picked:
        sys.exit("❌ 没有可加入的曲目")

    print("\n③ 创建歌单…")
    pid = yt.create_playlist(args.title, args.desc, privacy_status=args.privacy)
    uris = [t["videoId"] for t in picked]
    for i in range(0, len(uris), 100):
        yt.add_playlist_items(pid, uris[i:i + 100])
    print(f"✅ 已创建「{args.title}」，共 {len(uris)} 首（{args.privacy}）")
    print(f"   https://music.youtube.com/playlist?list={pid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
