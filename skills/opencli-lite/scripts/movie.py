#!/usr/bin/env python3
"""猫眼电影 —— 热映片单 + 影院票价（纯标准库，无需 key）。

命令:
  python3 movie.py hot                     # 正在热映（片名/评分/上映日期）
  python3 movie.py cinemas [城市]          # 影院列表+最低票价（默认上海）
  python3 movie.py cinemas 北京 --limit 5
  python3 movie.py hot --format json
"""
import json
import sys
import urllib.request
from datetime import datetime

UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
HDR = {'User-Agent': UA, 'Referer': 'https://m.maoyan.com/'}

# 常用城市 ID（猫眼）
CITY_ID = {
    '北京': 1, '上海': 10, '广州': 20, '深圳': 30, '成都': 59, '杭州': 50,
    '南京': 55, '武汉': 57, '重庆': 45, '西安': 42, '天津': 40, '苏州': 56,
    '长沙': 54, '郑州': 51, '沈阳': 38, '青岛': 36, '宁波': 52, '济南': 46,
    '合肥': 53, '福州': 37, '厦门': 39, '昆明': 35, '大连': 34, '无锡': 58,
    '佛山': 48, '东莞': 49, '石家庄': 41, '太原': 43, '南昌': 47, '南宁': 44,
}


def get(url, timeout=15):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def hot_list():
    return get('https://m.maoyan.com/ajax/movieOnInfoList?token=&optimus_uuid=&optimus_risk_level=&optimus_code=10')


def cinemas(city_id, day, limit):
    return get(f'https://m.maoyan.com/ajax/cinemaList?day={day}&offset=0&limit={limit}'
               f'&cityId={city_id}&districtId=-1')


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    fmt = 'json' if '--format' in args and 'json' in args else 'table'
    limit = 10
    if '--limit' in args:
        try:
            limit = int(args[args.index('--limit') + 1])
        except (IndexError, ValueError):
            pass
    cmd = args[0]

    if cmd == 'hot':
        d = hot_list()
        movies = d.get('movieList') or []
        if fmt == 'json':
            print(json.dumps({'ok': True, 'data': movies}, ensure_ascii=False, indent=1))
            return
        print(f'🎬 正在热映（{len(movies)} 部）\n')
        print(f"{'片名':24s}{'猫眼评分':8s}{'上映日期':12s}")
        print('-' * 48)
        for m in movies[:limit]:
            sc = m.get('sc')
            sc_s = f'{sc}' if sc and float(sc) > 0 else '暂无'
            print(f"{m.get('nm', '')[:22]:24s}{sc_s:8s}{m.get('rt', ''):12s}")
        coming = d.get('coming') or []
        if coming:
            print(f"\n📅 即将上映: {', '.join(m.get('nm', '') for m in coming[:6])}")

    elif cmd == 'cinemas':
        # 城市参数：中文名或数字 ID
        city_arg = '上海'
        for a in args[1:]:
            if not a.startswith('-') and not a.isdigit():
                city_arg = a
                break
        if city_arg.isdigit():
            city_id = int(city_arg)
            city_name = str(city_id)
        else:
            city_id = CITY_ID.get(city_arg)
            if not city_id:
                sys.exit(f'未收录城市「{city_arg}」，可用: {" ".join(CITY_ID)}，或直接传数字 cityId')
            city_name = city_arg
        day = datetime.now().strftime('%Y-%m-%d')
        d = cinemas(city_id, day, limit)
        cs = d.get('cinemas') or []
        if fmt == 'json':
            print(json.dumps({'ok': True, 'city': city_name, 'data': cs}, ensure_ascii=False, indent=1))
            return
        print(f'🎟 {city_name} 影院（{day}，{len(cs)} 家）\n')
        print(f"{'影院':28s}{'最低票价':8s}{'地址'}")
        print('-' * 60)
        for c in cs:
            price = c.get('sellPrice')
            print(f"{c.get('nm', '')[:26]:28s}{('¥' + str(price)) if price else '—':8s}{c.get('addr', '')[:24]}")
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main()
