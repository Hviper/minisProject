#!/usr/bin/env python3
"""12306 车次/余票查询 —— 纯标准库，零依赖。

用法:
  python3 rail12306.py 北京 上海 2026-11-16
  python3 rail12306.py 北京南 上海虹桥 2026-11-16 --limit 10 --format json

支持站名: 中文名（北京）、电报码（BJP）、拼音（beijing）。
原理: 访问 /otn/leftTicket/init 拿匿名 Cookie → 查 /otn/leftTicket/queryG（端点自动轮转）。
"""
import json
import os
import sys
import time
import urllib.request

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/127.0 Safari/537.36')
BASE = 'https://kyfw.12306.cn'
INIT_URL = BASE + '/otn/leftTicket/init'
STATION_URL = BASE + '/otn/resources/js/framework/station_name.js'
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')
CACHE_FILE = os.path.join(CACHE_DIR, 'stations.js')
CACHE_TTL = 7 * 86400
ENDPOINTS = ['queryG', 'queryO', 'queryZ', 'queryA']


def get(url, headers=None, timeout=20):
    h = {'User-Agent': UA, 'Accept': 'application/json, text/javascript, */*; q=0.01'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace'), r.headers


def load_stations():
    os.makedirs(CACHE_DIR, exist_ok=True)
    text = None
    if os.path.exists(CACHE_FILE) and time.time() - os.path.getmtime(CACHE_FILE) < CACHE_TTL:
        text = open(CACHE_FILE, encoding='utf-8').read()
    if not text:
        text, _ = get(STATION_URL)
        open(CACHE_FILE, 'w', encoding='utf-8').write(text)
    import re
    m = re.search(r"'([^']+)'", text)
    if not m:
        sys.exit('解析 station_name.js 失败')
    stations = []
    for rec in m.group(1).split('@'):
        p = rec.split('|')
        if len(p) < 8 or not p[2]:
            continue
        stations.append({'name': p[1], 'code': p[2], 'pinyin': p[3], 'abbr': p[0], 'city': p[7]})
    return stations


def resolve_station(term, stations):
    t = term.strip()
    for s in stations:
        if s['name'] == t:
            return s
    if t.upper() == t and len(t) <= 4 and t.isalpha():
        for s in stations:
            if s['code'] == t.upper():
                return s
    lower = t.lower()
    for s in stations:
        if s['pinyin'] == lower or s['abbr'] == lower:
            return s
    matches = [s for s in stations if lower in s['pinyin'] or lower in s['abbr']]
    if len(matches) == 1:
        return matches[0]
    if matches:
        names = '、'.join(s['name'] for s in matches[:8])
        sys.exit(f'站名"{term}"有歧义，候选: {names}')
    sys.exit(f'找不到车站: {term}')


def mint_session():
    _, headers = get(INIT_URL, {'Referer': BASE + '/otn/leftTicket/init'})
    cookies = headers.get_all('Set-Cookie') or []
    parts = [c.split(';')[0] for c in cookies if c]
    if not parts:
        sys.exit('12306 未返回会话 Cookie')
    return '; '.join(parts)


def query(cookie, from_code, to_code, date):
    params = (f'leftTicketDTO.train_date={date}&leftTicketDTO.from_station={from_code}'
              f'&leftTicketDTO.to_station={to_code}&purpose_codes=ADULT')
    headers = {'Referer': INIT_URL, 'Cookie': cookie}
    queue = list(ENDPOINTS)
    tried = set()
    last = ''
    while queue:
        ep = queue.pop(0)
        if ep in tried:
            continue
        tried.add(ep)
        url = f'{BASE}/otn/leftTicket/{ep}?{params}'
        text, _ = get(url, headers)
        last = text
        try:
            data = json.loads(text)
        except Exception:
            continue
        c_url = str(data.get('c_url') or '')
        if c_url:
            rotated = c_url.replace('leftTicket/', '').strip()
            if rotated and rotated not in tried:
                queue.insert(0, rotated)
            continue
        if isinstance(data.get('data', {}).get('result'), list):
            return data['data']['result']
    sys.exit(f'12306 所有查询端点均失败，最后响应: {last[:150]}')


def parse_rows(rows, station_by_code):
    out = []
    for line in rows:
        f = line.split('|')
        if len(f) < 33:
            continue
        out.append({
            'code': f[3], 'from': station_by_code.get(f[6], f[6]),
            'to': station_by_code.get(f[7], f[7]),
            'start': f[8], 'arrive': f[9], 'duration': f[10],
            'bookable': (f[11].strip() == 'Y') or (f[1].strip() == '预订'),
            'business': f[32], 'first': f[31], 'second': f[30],
            'soft_sleeper': f[23], 'hard_sleeper': f[28],
            'hard_seat': f[29], 'no_seat': f[26],
        })
    return out


def main():
    args = [a for a in sys.argv[1:]]
    fmt = 'table'
    limit = 50
    rest = []
    i = 0
    while i < len(args):
        if args[i] in ('--format', '-f') and i + 1 < len(args):
            fmt = args[i + 1]; i += 2
        elif args[i] == '--limit' and i + 1 < len(args):
            limit = int(args[i + 1]); i += 2
        elif args[i] in ('-h', '--help'):
            print(__doc__); return
        else:
            rest.append(args[i]); i += 1
    if len(rest) < 3:
        print(__doc__); sys.exit(1)
    frm, to, date = rest[0], rest[1], rest[2]

    stations = load_stations()
    s_from = resolve_station(frm, stations)
    s_to = resolve_station(to, stations)
    station_by_code = {}
    for s in stations:
        station_by_code.setdefault(s['code'], s['name'])

    cookie = mint_session()
    rows = query(cookie, s_from['code'], s_to['code'], date)
    trains = parse_rows(rows, station_by_code)[:limit]

    if fmt == 'json':
        print(json.dumps({'ok': True, 'from': s_from['name'], 'to': s_to['name'],
                          'date': date, 'count': len(trains), 'data': trains},
                         ensure_ascii=False, indent=1))
    else:
        print(f"{s_from['name']} → {s_to['name']}  {date}  共 {len(trains)} 趟\n")
        print(f"{'车次':8s}{'出发':6s}{'到达':6s}{'历时':7s}{'二等':6s}{'一等':6s}{'商务':4s}")
        print('-' * 66)
        for t in trains:
            def c(v):
                return v if v and v != '无' else ('无' if v == '无' else '—')
            print(f"{t['code']:8s}{t['start']:6s}{t['arrive']:6s}{t['duration']:7s}"
                  f"{c(t['second']):6s}{c(t['first']):6s}{c(t['business']):4s}")


if __name__ == '__main__':
    main()
