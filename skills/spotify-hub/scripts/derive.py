#!/usr/bin/env python3
"""
收藏派生歌单工具（不依赖已废弃的 /recommendations 与 related-artists）。

子命令:
  recent  拉取最近收藏的 N 首（含每位艺人的 genres），输出 JSON 供分析
  build   按给定的艺人清单搜索曲目，建私密歌单并写入

用法:
  python3 derive.py recent --limit 20 --market CN
  python3 derive.py build --spec spec.json
"""
import argparse
import json
import os
import sys

try:
    from spotipy import Spotify
    from spotipy.oauth2 import SpotifyOAuth
except ImportError:
    sys.exit("缺少 spotipy：pip install spotipy")

CACHE_PATH = os.path.expanduser("~/.config/spotify/cache")
SCOPE = " ".join([
    "user-library-read", "user-library-modify",
    "playlist-read-private", "playlist-modify-public",
    "playlist-modify-private", "user-read-private",
    "user-top-read", "user-read-recently-played",
])


def get_sp():
    auth = SpotifyOAuth(
        client_id=os.environ["SPOTIPY_CLIENT_ID"],
        client_secret=os.environ["SPOTIPY_CLIENT_SECRET"],
        redirect_uri=os.environ.get("SPOTIPY_REDIRECT_URI", "http://127.0.0.1:8888/callback"),
        scope=SCOPE,
        cache_path=CACHE_PATH,
    )
    return Spotify(auth_manager=auth)


def cmd_recent(sp, args):
    res = sp.current_user_saved_tracks(limit=min(args.limit, 50), market=args.market)
    items = res.get("items", [])
    out = []
    artist_cache = {}
    for it in items:
        tr = it.get("track") or {}
        if not tr.get("id"):
            continue
        artists = tr.get("artists") or []
        aid = artists[0]["id"] if artists else None
        genres = []
        if aid:
            if aid not in artist_cache:
                try:
                    artist_cache[aid] = (sp.artist(aid) or {}).get("genres") or []
                except Exception:
                    artist_cache[aid] = []
            genres = artist_cache[aid]
        out.append({
            "added_at": it.get("added_at"),
            "name": tr.get("name"),
            "uri": tr.get("uri"),
            "album": (tr.get("album") or {}).get("name"),
            "artists": [a.get("name") for a in artists],
            "artist_ids": [a.get("id") for a in artists],
            "genres": genres,
            "popularity": tr.get("popularity"),
        })
    print(json.dumps({"count": len(out), "tracks": out}, ensure_ascii=False, indent=2))


def cmd_build(sp, args):
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    name = spec.get("name") or "收藏衍生"
    public = bool(spec.get("public", False))
    market = spec.get("market") or args.market
    artists = spec.get("artists") or []
    exclude = {u for u in (spec.get("exclude_uris") or [])}
    target = int(spec.get("target") or 100)

    picked, seen = [], set()
    log = []
    for entry in artists:
        if len(picked) >= target:
            break
        aname = entry["name"] if isinstance(entry, dict) else str(entry)
        want = int(entry.get("count", 2)) if isinstance(entry, dict) else 2
        got = 0
        try:
            r = sp.search(q=f'artist:"{aname}"', type="track", limit=20, market=market)
        except Exception as e:
            log.append({"artist": aname, "error": str(e)})
            continue
        for tr in ((r.get("tracks") or {}).get("items") or []):
            if got >= want or len(picked) >= target:
                break
            uri = tr.get("uri")
            if not uri or uri in exclude or uri in seen:
                continue
            # 只取确实由该艺人（或其合作）参与的曲目
            names = {a.get("name", "").lower() for a in (tr.get("artists") or [])}
            if aname.lower() not in names:
                continue
            seen.add(uri)
            picked.append({"uri": uri, "name": tr.get("name"),
                           "artist": ", ".join(a.get("name", "") for a in (tr.get("artists") or [])),
                           "album": (tr.get("album") or {}).get("name"),
                           "popularity": tr.get("popularity")})
            got += 1
        log.append({"artist": aname, "requested": want, "got": got})

    # 补足：按 seed 艺人继续搜索
    for aname in spec.get("fallback_artists") or []:
        if len(picked) >= target:
            break
        try:
            r = sp.search(q=f'artist:"{aname}"', type="track", limit=20, market=market)
        except Exception:
            continue
        for tr in ((r.get("tracks") or {}).get("items") or []):
            if len(picked) >= target:
                break
            uri = tr.get("uri")
            if not uri or uri in exclude or uri in seen:
                continue
            seen.add(uri)
            picked.append({"uri": uri, "name": tr.get("name"),
                           "artist": ", ".join(a.get("name", "") for a in (tr.get("artists") or [])),
                           "album": (tr.get("album") or {}).get("name")})

    if not picked:
        sys.exit("没有搜到任何可用曲目")

    if args.dry_run:
        print(json.dumps({"name": name, "count": len(picked), "tracks": picked, "log": log},
                         ensure_ascii=False, indent=2))
        return

    pl = sp.user_playlist_create(sp.me()["id"], name, public=public,
                                 description=spec.get("description", "由 Minis 按收藏风格衍生"))
    # 每批最多 100 个 uri
    uris = [p["uri"] for p in picked]
    for i in range(0, len(uris), 100):
        sp.playlist_add_items(pl["id"], uris[i:i + 100])
    print(json.dumps({
        "playlist": name,
        "url": pl.get("external_urls", {}).get("spotify"),
        "id": pl.get("id"),
        "public": public,
        "added": len(uris),
        "tracks": picked,
        "log": log,
    }, ensure_ascii=False, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", default="CN")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("recent")
    r.add_argument("--limit", type=int, default=20)
    r.set_defaults(func=cmd_recent)
    b = sub.add_parser("build")
    b.add_argument("--spec", required=True)
    b.add_argument("--dry-run", action="store_true")
    b.set_defaults(func=cmd_build)
    args = ap.parse_args()
    sp = get_sp()
    args.func(sp, args)


if __name__ == "__main__":
    main()
