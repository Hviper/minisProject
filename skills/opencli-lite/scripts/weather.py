#!/usr/bin/env python3
"""天气查询 —— 纯标准库，零依赖（Open-Meteo 免费 API，无需 key）。

用法:
  python3 weather.py 上海
  python3 weather.py 北京 --days 3
  python3 weather.py Shanghai --format json
"""
import json
import sys
import urllib.parse
import urllib.request

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/127.0 Safari/537.36'
WMO = {0: '晴', 1: '基本晴', 2: '多云', 3: '阴', 45: '雾', 48: '冻雾',
       51: '小毛毛雨', 53: '毛毛雨', 55: '大毛毛雨', 61: '小雨', 63: '中雨', 65: '大雨',
       66: '冻雨', 67: '强冻雨', 71: '小雪', 73: '中雪', 75: '大雪', 77: '米雪',
       80: '小阵雨', 81: '阵雨', 82: '强阵雨', 85: '小阵雪', 86: '大阵雪',
       95: '雷暴', 96: '雷暴伴冰雹', 99: '强雷暴伴冰雹'}


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def geocode(name):
    q = urllib.parse.quote(name)
    data = get(f'https://geocoding-api.open-meteo.com/v1/search?name={q}&count=3&language=zh&format=json')
    results = data.get('results') or []
    if not results:
        sys.exit(f'找不到地点: {name}')
    return results


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    fmt = 'json' if '--format' in args and 'json' in args else 'table'
    days = 3
    if '--days' in args:
        try:
            days = int(args[args.index('--days') + 1])
        except (IndexError, ValueError):
            pass
    name = ' '.join(a for a in args if not a.startswith('-') and a not in ('table', 'json') and not a.isdigit())
    if not name:
        sys.exit('请提供地点名，如: python3 weather.py 上海')

    loc = geocode(name)[0]
    lat, lon = loc['latitude'], loc['longitude']
    label = f"{loc.get('name', name)}（{loc.get('admin1', '')} {loc.get('country', '')}）"
    data = get(f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}'
               f'&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m'
               f'&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code'
               f'&timezone=auto&forecast_days={min(days, 16)}')

    if fmt == 'json':
        print(json.dumps({'ok': True, 'location': label, 'lat': lat, 'lon': lon, 'data': data},
                         ensure_ascii=False, indent=1))
        return

    cur = data.get('current', {})
    print(f"📍 {label}  （{lat:.2f}, {lon:.2f}）\n")
    print(f"当前: {WMO.get(cur.get('weather_code'), '?')}  {cur.get('temperature_2m', '?')}°C "
          f"(体感 {cur.get('apparent_temperature', '?')}°C)  湿度 {cur.get('relative_humidity_2m', '?')}% "
          f"风速 {cur.get('wind_speed_10m', '?')} km/h\n")
    daily = data.get('daily', {})
    dates = daily.get('time', [])
    print(f"{'日期':12s}{'白天':8s}{'夜间':8s}{'降水概率':10s}天气")
    print('-' * 52)
    for i, d in enumerate(dates):
        code = daily.get('weather_code', [])[i] if i < len(daily.get('weather_code', [])) else None
        pop = daily.get('precipitation_probability_max', [])
        print(f"{d:12s}{daily['temperature_2m_max'][i]:>6.1f}°C "
              f"{daily['temperature_2m_min'][i]:>6.1f}°C "
              f"{(str(pop[i]) + '%') if i < len(pop) and pop[i] is not None else '—':>8s}  {WMO.get(code, '?')}")


if __name__ == '__main__':
    main()
