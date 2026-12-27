#!/usr/bin/env python3
"""CoinGecko 加密货币行情 —— 纯标准库，零依赖，无需 API key。

用法:
  python3 coins.py top --limit 10              # 市值前 N 币种
  python3 coins.py price bitcoin ethereum      # 指定币种实时价
  python3 coins.py trending                    # 24h 搜索趋势
"""
import json
import sys
import time
import urllib.request

BASE = 'https://api.coingecko.com/api/v3'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/127.0 Safari/537.36'


def api(path, params=''):
    url = f'{BASE}{path}' + (f'?{params}' if params else '')
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            if attempt == 2:
                sys.exit(f'请求失败: {e}')
            time.sleep(3 * (attempt + 1))


def fmt_usd(v):
    if v is None:
        return '—'
    if v >= 1e12:
        return f'{v/1e12:.2f}T'
    if v >= 1e9:
        return f'{v/1e9:.1f}B'
    if v >= 1e6:
        return f'{v/1e6:.1f}M'
    return f'{v:,.2f}'


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    cmd = args[0]
    fmt = 'json' if '--format' in args and 'json' in args else 'table'
    limit = 10
    if '--limit' in args:
        try:
            limit = int(args[args.index('--limit') + 1])
        except (IndexError, ValueError):
            pass

    if cmd == 'top':
        data = api('/coins/markets',
                   f'vs_currency=usd&order=market_cap_desc&per_page={limit}&page=1&price_change_percentage=24h')
        if fmt == 'json':
            print(json.dumps({'ok': True, 'data': data}, ensure_ascii=False))
            return
        print(f"{'#':>2} {'币种':12s}{'价格':>14s}{'24h%':>9s}{'市值':>10s}")
        print('-' * 50)
        for c in data:
            chg = c.get('price_change_percentage_24h')
            chg_s = f'{chg:+.2f}%' if chg is not None else '—'
            print(f"{c['market_cap_rank']:>2} {c['symbol'].upper():12s}"
                  f"{c['current_price']:>14,.4f}{chg_s:>9s}{fmt_usd(c['market_cap']):>10s}")

    elif cmd == 'price':
        ids = [a for a in args[1:] if not a.startswith('-') and a not in ('table', 'json')]
        if not ids:
            ids = ['bitcoin', 'ethereum']
        data = api('/simple/price',
                   f'ids={",".join(ids)}&vs_currencies=usd,cny&include_24hr_change=true')
        if fmt == 'json':
            print(json.dumps({'ok': True, 'data': data}, ensure_ascii=False))
            return
        for k, v in data.items():
            chg = v.get('usd_24h_change')
            chg_s = f'{chg:+.2f}%' if chg is not None else '—'
            print(f"{k:12s} ${v.get('usd', 0):>12,.2f}  ¥{v.get('cny', 0):>12,.2f}  24h {chg_s}")

    elif cmd == 'trending':
        data = api('/search/trending')
        coins = [c['item'] for c in data.get('coins', [])]
        if fmt == 'json':
            print(json.dumps({'ok': True, 'data': coins}, ensure_ascii=False))
            return
        for i, c in enumerate(coins, 1):
            print(f"{i:>2}. {c['symbol'].upper():10s} {c['name'][:28]:28s} rank={c.get('market_cap_rank')}")

    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main()
