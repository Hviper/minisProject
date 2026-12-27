#!/usr/bin/env python3
"""技术社区热榜 —— 纯标准库，零依赖（官方公开 API）。

用法:
  python3 hot.py hn --limit 15       # Hacker News 热榜
  python3 hot.py v2ex --limit 15     # V2EX 热门话题
  python3 hot.py all --limit 10      # 两者一起
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/127.0 Safari/537.36'


def get(url, timeout=15):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def hn_items(limit):
    ids = get('https://hacker-news.firebaseio.com/v0/topstories.json')[:limit]

    def one(i):
        try:
            return get(f'https://hacker-news.firebaseio.com/v0/item/{i}.json')
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        items = [x for x in ex.map(one, ids) if x]
    return [{'title': it.get('title', ''), 'url': it.get('url') or f"https://news.ycombinator.com/item?id={it['id']}",
             'score': it.get('score', 0), 'comments': it.get('descendants', 0),
             'author': it.get('by', '')} for it in items]


def v2ex_items(limit):
    data = get('https://www.v2ex.com/api/topics/hot.json')[:limit]
    return [{'title': t.get('title', ''), 'url': t.get('url', ''),
             'replies': t.get('replies', 0), 'node': (t.get('node') or {}).get('title', ''),
             'author': (t.get('member') or {}).get('username', '')} for t in data]


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    src = args[0]
    fmt = 'json' if '--format' in args and 'json' in args else 'table'
    limit = 15
    if '--limit' in args:
        try:
            limit = int(args[args.index('--limit') + 1])
        except (IndexError, ValueError):
            pass

    out = {}
    if src in ('hn', 'all'):
        out['hn'] = hn_items(limit)
    if src in ('v2ex', 'all'):
        out['v2ex'] = v2ex_items(limit)
    if not out:
        print(__doc__)
        sys.exit(1)

    if fmt == 'json':
        print(json.dumps({'ok': True, 'data': out}, ensure_ascii=False, indent=1))
        return

    if 'hn' in out:
        print('=== Hacker News 热榜 ===')
        for i, it in enumerate(out['hn'], 1):
            print(f"{i:>2}. [{it['score']:>4}分 {it['comments']:>3}评] {it['title'][:70]}")
            print(f"    {it['url'][:100]}")
        print()
    if 'v2ex' in out:
        print('=== V2EX 热门话题 ===')
        for i, it in enumerate(out['v2ex'], 1):
            print(f"{i:>2}. [{it['replies']:>3}回复] {it['title'][:70]}  〔{it['node']}〕")
            print(f"    {it['url']}")


if __name__ == '__main__':
    main()
