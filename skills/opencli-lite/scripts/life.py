#!/usr/bin/env python3
"""生活查询 —— 快递物流 / IP 归属地 / 空气质量（纯标准库，无需 key）。

命令:
  python3 life.py express <快递公司> <单号>      # 快递100 物流轨迹
  python3 life.py ip                            # 本机出口 IP 归属地
  python3 life.py air [城市]                    # 空气质量（Open-Meteo）
支持公司代码: zhongtong(中通) yuantong(圆通) shunfeng(顺丰) yunda(韵达)
             youzhengguonei(邮政) jd(京东) ems mehr
"""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/127.0 Safari/537.36')

EXTRA_HEADERS = {'Accept-Language': 'zh-CN,zh;q=0.9'}


def http(url, headers=None, timeout=20):
    h = {'User-Agent': UA}
    h.update(EXTRA_HEADERS)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def express(com, no, phone=''):
    """快递100 网页查询接口（免 key）。"""
    url = f'https://www.kuaidi100.com/query?type={urllib.parse.quote(com)}&postid={urllib.parse.quote(no)}&temp={time.time()}&phone={phone}'
    text = http(url, {'Referer': 'https://www.kuaidi100.com/'})
    d = json.loads(text)
    return d


def ip_info():
    return json.loads(http('http://ip-api.com/json/?lang=zh-CN'))


def air(city):
    # 地理编码
    q = urllib.parse.quote(city)
    geo = json.loads(http(f'https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1&language=zh&format=json'))
    results = geo.get('results') or []
    if not results:
        sys.exit(f'找不到地点: {city}')
    loc = results[0]
    lat, lon = loc['latitude'], loc['longitude']
    d = json.loads(http(
        f'https://air-quality-api.open-meteo.com/v1/air-quality?latitude={lat}&longitude={lon}'
        '&current=pm10,pm2_5,european_aqi,us_aqi,ozone&timezone=auto'))
    return loc, d


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    fmt = 'json' if '--format' in args and 'json' in args else 'table'
    cmd = args[0]
    positional = [a for a in args[1:] if not a.startswith('-')]

    if cmd == 'express':
        if len(positional) < 2:
            print(__doc__)
            sys.exit(1)
        com, no = positional[0], positional[1]
        phone = positional[2] if len(positional) > 2 else ''
        d = express(com, no, phone)
        if fmt == 'json':
            print(json.dumps({'ok': True, 'data': d}, ensure_ascii=False, indent=1))
            return
        if d.get('status') != '200' and d.get('message') != 'ok':
            print(f"查询失败: {d.get('message')}")
            return
        state_map = {0: '在途', 1: '已揽收', 2: '疑难件', 3: '已签收', 4: '退签', 5: '派送中', 6: '退回', 7: '转投'}
        com_name = d.get('com') or com
        print(f"📦 {com_name}  {d.get('nu')}  状态: {state_map.get(d.get('state'), d.get('state'))}\n")
        for it in (d.get('data') or []):
            print(f"  {it.get('time')}  {it.get('context')}")

    elif cmd == 'ip':
        d = ip_info()
        if fmt == 'json':
            print(json.dumps(d, ensure_ascii=False, indent=1))
            return
        if d.get('status') == 'success':
            print(f"IP: {d.get('query')}")
            print(f"位置: {d.get('country')} {d.get('regionName')} {d.get('city')}")
            print(f"ISP: {d.get('isp')}")
        else:
            print(f"查询失败: {d.get('message')}")

    elif cmd == 'air':
        city = positional[0] if positional else '上海'
        loc, d = air(city)
        cur = d.get('current') or {}
        if fmt == 'json':
            print(json.dumps({'ok': True, 'location': loc.get('name'), 'data': d}, ensure_ascii=False, indent=1))
            return
        print(f"🌫 {loc.get('name')}（{loc.get('admin1', '')}）")
        print(f"  AQI(欧标): {cur.get('european_aqi')}   AQI(美标): {cur.get('us_aqi')}")
        print(f"  PM2.5: {cur.get('pm2_5')} μg/m³   PM10: {cur.get('pm10')} μg/m³   O₃: {cur.get('ozone')} μg/m³")
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main()
