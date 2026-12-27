#!/usr/bin/env python3
"""60s API 资讯/生活数据 —— 纯标准库，零依赖。

命令:
  python3 news.py daily              每日 60 秒早报
  python3 news.py hot [weibo|zhihu|baidu|douyin|bili|all]   热搜/热榜
  python3 news.py gold               金价
  python3 news.py fuel               油价（接口目前固定返回北京）
  python3 news.py rate               汇率（常用币种，CNY 基准）
  python3 news.py lunar              黄历/农历
  python3 news.py today              历史上的今天
  python3 news.py fanyi <文本>       翻译
  python3 news.py kfc                疯狂星期四文案
  python3 news.py moyu               摸鱼日历
  python3 news.py epic               Epic 免费游戏
  python3 news.py it                 IT 新闻
  python3 news.py ai                 AI 新闻
通用: --format json 输出原始 JSON；--limit N 限制条数（默认 15）
"""
import json
import sys
import time
import urllib.request
import urllib.parse

BASE = 'https://60s.viki.moe/v2'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/127.0 Safari/537.36')
MIN_INTERVAL = 1.6      # 60s 公共实例限流保护
_last = [0.0]


def get(path, params=None, retries=3):
    """带限速与 429 退避重试的 GET。"""
    url = BASE + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    for attempt in range(retries):
        wait = MIN_INTERVAL - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=20) as r:
                _last[0] = time.time()
                d = json.loads(r.read().decode())
                if d.get('code') == 200:
                    return d.get('data')
                raise RuntimeError(d.get('message', 'unknown error'))
        except Exception as e:
            _last[0] = time.time()
            msg = str(e)
            if '429' in msg and attempt < retries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            if attempt == retries - 1:
                sys.exit(f'请求失败: {msg[:120]}')
            time.sleep(2)
    sys.exit('请求失败')


# ---------- 各数据类型渲染 ----------

def render_daily(d):
    print(f"📰 每日 60 秒读懂世界 · {d.get('date')} {d.get('day_of_week', '')} {d.get('lunar_date', '')}\n")
    for i, n in enumerate(d.get('news') or [], 1):
        print(f'{i:>2}. {n}')
    if d.get('tip'):
        print(f"\n{d['tip']}")


def render_hot(name, data, limit):
    titles = {'weibo': '微博热搜', 'zhihu': '知乎热榜', 'baidu': '百度热搜',
              'douyin': '抖音热榜', 'bili': 'B站热榜'}
    print(f'\n=== {titles.get(name, name)} ===')
    for i, item in enumerate((data or [])[:limit], 1):
        t = item.get('title') or item.get('name') or ''
        hv = (item.get('hot_value') or item.get('score_desc') or
              item.get('hot_value_desc') or item.get('score') or '')
        if isinstance(hv, int):
            hv = f'{hv/1e4:.1f}w'
        print(f'{i:>2}. {t[:60]}' + (f'  [{hv}]' if hv else ''))


# 油价网省份 slug 映射（qiyoujiage.com/{slug}.shtml）
PROVINCE_SLUG = {
    '北京': 'beijing', '上海': 'shanghai', '天津': 'tianjin', '重庆': 'chongqing',
    '广东': 'guangdong', '江苏': 'jiangsu', '浙江': 'zhejiang', '湖北': 'hubei',
    '江西': 'jiangxi', '湖南': 'hunan', '安徽': 'anhui', '福建': 'fujian',
    '四川': 'sichuan', '山东': 'shandong', '河南': 'henan', '河北': 'hebei',
    '山西': 'shanxi', '陕西': 'shaanxi', '辽宁': 'liaoning', '吉林': 'jilin',
    '黑龙江': 'heilongjiang', '云南': 'yunnan', '贵州': 'guizhou', '广西': 'guangxi',
    '海南': 'hainan', '甘肃': 'gansu', '青海': 'qinghai', '宁夏': 'ningxia',
    '新疆': 'xinjiang', '西藏': 'xizang', '内蒙古': 'neimenggu',
}


def fuel_province(city):
    """从油价网抓取指定省份油价（免 key）。"""
    slug = PROVINCE_SLUG.get(city)
    if not slug:
        return None
    import re
    html = urllib.request.urlopen(urllib.request.Request(
        f'http://www.qiyoujiage.com/{slug}.shtml',
        headers={'User-Agent': UA}), timeout=20).read().decode('utf-8', 'replace')
    items = re.findall(r'<dt>[^<]*?([0-9]{1,2}#?(?:汽油|柴油)?[^<]*)</dt>\s*<dd>([0-9.]+)</dd>', html)
    got = {k.strip(): v for k, v in items if '#' in k}
    if not got:
        return None
    return {'region': city, 'items': [{'name': k, 'price_desc': v + ' 元/升'} for k, v in got.items()]}


def render_gold(d):
    for m in d.get('metals') or []:
        print(f"{m.get('name')}: 卖出 {m.get('sell_price')} {m.get('unit')}  "
              f"(今日 {m.get('today_price')} / 高 {m.get('high_price')} / 低 {m.get('low_price')})")
    for s in (d.get('stores') or [])[:3]:
        print(f"品牌 {s.get('name')}: {s.get('price')}")
    print(f"更新: {d.get('date')}")


def render_fuel(d):
    print(f"⛽ 油价 · {d.get('region')}")
    for it in d.get('items') or []:
        print(f"  {it.get('name')}: {it.get('price_desc')}")
    if d.get('trend'):
        print(f"  趋势: {d.get('trend')}")


def render_rate(d, limit=12):
    common = ['USD', 'EUR', 'JPY', 'HKD', 'GBP', 'KRW', 'AUD', 'CAD', 'SGD', 'THB', 'RUB', 'CHF']
    rates = {r['currency']: r['rate'] for r in (d.get('rates') or [])}
    print(f"💱 汇率基准 1 CNY（更新 {d.get('updated')}）")
    for c in common[:limit]:
        if c in rates and rates[c]:
            print(f"  1 {c} = {1/rates[c]:.4f} CNY    (1 CNY = {rates[c]:.4f} {c})")


def render_lunar(d):
    s, l = d.get('solar') or {}, d.get('lunar') or {}
    term = (d.get('term') or {}).get('stage') or {}
    print(f"📅 {s.get('full')} {s.get('week_desc', '')}")
    print(f"农历 {l.get('year')}年 {l.get('month')}月{l.get('day')}  {term.get('name') or ''}")
    zodiac = d.get('zodiac') or {}
    constellation = d.get('constellation') or {}
    print(f"生肖 {zodiac.get('year') or ''}  星座 {constellation.get('name') or ''}")
    taboo = d.get('taboo') or {}
    day = taboo.get('day') or {}
    print(f"宜: {day.get('recommends') or '-'}")
    print(f"忌: {day.get('avoids') or '-'}")
    holiday = d.get('legal_holiday')
    if holiday:
        print(f"假期: {holiday.get('name') or holiday}")


def render_today(d, limit):
    print(f"📜 历史上的今天 · {d.get('date')}")
    for it in (d.get('items') or [])[:limit]:
        print(f"  {it.get('year')}: {it.get('title')}")


def render_translate(d):
    s, t = d.get('source') or {}, d.get('target') or {}
    print(f"{s.get('text')} ({s.get('type_desc')}) → {t.get('text')} ({t.get('type_desc')})")
    if t.get('pronounce'):
        print(f"  发音: {t.get('pronounce')}")


def render_kfc(d):
    print(d.get('kfc') or '')


def render_moyu(d):
    date = d.get('date') or {}
    today = d.get('today') or {}
    print(f"🐟 摸鱼日历 · {date.get('gregorian')} {date.get('weekday')}")
    print(f"  今天: {'休息' if today.get('isWeekend') or today.get('isHoliday') else '上班'}"
          f"  {today.get('holidayName') or today.get('solarTerm') or ''}")
    for key, label in (('nextHoliday', '下个假期'), ('nextWeekend', '下个周末')):
        v = d.get(key)
        if isinstance(v, dict) and v:
            print(f"  {label}: {v.get('name') or v.get('date') or v.get('startDate') or ''}")
    cd = d.get('countdown')
    if isinstance(cd, dict):
        parts = []
        for k, v in cd.items():
            label = {'toWeekEnd': '周末', 'toFriday': '周五', 'toMonthEnd': '月末', 'toYearEnd': '年末'}.get(k, k)
            parts.append(f'{label} {v} 天')
        if parts:
            print('  倒计时: ' + ' / '.join(parts))
    if d.get('moyuQuote'):
        print(f"  「{d.get('moyuQuote')}」")


def render_epic(data, limit):
    print('🎮 Epic 免费游戏')
    for g in (data or [])[:limit]:
        print(f"  {g.get('title')}  原价 {g.get('original_price_desc')}  "
              f"{'【现在免费】' if g.get('is_free_now') else ''}")
        print(f"    {g.get('description', '')[:70]}")


def render_it(data, limit, label='IT 新闻'):
    print(f'📰 {label}')
    # 兼容两种结构: list[{title,...}] 或 {date, news:[str]}
    if isinstance(data, dict):
        news = data.get('news') or []
        if data.get('date'):
            print(f"  （{data['date']}）")
        for n in news[:limit]:
            print(f"  · {n}")
        if not news:
            print('  暂无数据（上游为空）')
        return
    for it in (data or [])[:limit]:
        print(f"  {it.get('title')}")
        if it.get('created'):
            print(f"    {it.get('created')}")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    fmt = 'json' if ('--format' in args and args[args.index('--format') + 1:args.index('--format') + 2] == ['json']) else 'text'
    limit = 15
    if '--limit' in args:
        try:
            limit = int(args[args.index('--limit') + 1])
        except (IndexError, ValueError):
            pass
    positional = [a for a in args[1:] if not a.startswith('-') and not a.isdigit()]

    cmd = args[0]
    if cmd == 'daily':
        d = get('/60s')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_daily(d)
    elif cmd == 'hot':
        which = positional[0] if positional else 'all'
        names = ['weibo', 'zhihu', 'baidu', 'douyin', 'bili'] if which == 'all' else [which]
        endpoints = {'weibo': '/weibo', 'zhihu': '/zhihu', 'baidu': '/baidu/hot',
                     'douyin': '/douyin', 'bili': '/bili'}
        out = {}
        for n in names:
            try:
                out[n] = get(endpoints.get(n, f'/{n}'))
            except SystemExit:
                out[n] = []
        if fmt == 'json': print(json.dumps(out, ensure_ascii=False, indent=1)); return
        for n in names:
            data = out.get(n) or []
            if not data:
                print(f'\n=== {n} 热榜获取失败（上游可能临时不可用）===')
                continue
            render_hot(n, data, limit)
    elif cmd == 'gold':
        d = get('/gold-price')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_gold(d)
    elif cmd == 'fuel':
        d = None
        if positional:
            try:
                d = fuel_province(positional[0])
            except Exception:
                d = None
        if d is None:
            d = get('/fuel-price')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_fuel(d)
    elif cmd == 'rate':
        d = get('/exchange-rate')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_rate(d)
    elif cmd == 'lunar':
        d = get('/lunar')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_lunar(d)
    elif cmd == 'today':
        d = get('/today-in-history')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_today(d, limit)
    elif cmd == 'fanyi':
        text = ' '.join(positional) or 'hello'
        d = get('/fanyi', {'text': text})
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_translate(d)
    elif cmd == 'kfc':
        d = get('/kfc')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_kfc(d)
    elif cmd == 'moyu':
        d = get('/moyu')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_moyu(d)
    elif cmd == 'epic':
        d = get('/epic')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_epic(d, limit)
    elif cmd in ('it', 'ai'):
        d = get('/it-news' if cmd == 'it' else '/ai-news')
        if fmt == 'json': print(json.dumps(d, ensure_ascii=False, indent=1)); return
        render_it(d, limit, 'IT 新闻' if cmd == 'it' else 'AI 新闻')
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main()
