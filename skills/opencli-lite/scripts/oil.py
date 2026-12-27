#!/usr/bin/env python3
"""油价趋势分析 —— 各省成品油调价历史（东方财富公开数据，免 key）。

命令:
  python3 oil.py                     # 默认上海，近半年
  python3 oil.py 江西                # 指定省份
  python3 oil.py 江西 --days 90      # 近 90 天
  python3 oil.py 江西 --chart        # 生成走势图 /var/minis/workspace/oil_trend.png
  python3 oil.py 江西 --format json
支持省份: 31 省市中文名（北京/上海/广东/江苏/浙江/湖北/江西/湖南/四川/山东…）
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

API = 'https://datacenter-web.eastmoney.com/api/data/v1/get'
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0 Safari/537.36',
      'Referer': 'https://data.eastmoney.com/'}
CHART_PATH = '/var/minis/workspace/oil_trend.png'
SPARK = '▁▂▃▄▅▆▇█'


def fetch(province):
    filt = urllib.parse.quote(f'(CITYNAME="{province}")')
    url = (f'{API}?reportName=RPTA_WEB_YJ_JH&columns=ALL&pageSize=500'
           f'&sortColumns=DIM_DATE&sortTypes=-1&filter={filt}')
    req = urllib.request.Request(url, headers=UA)
    d = json.loads(urllib.request.urlopen(req, timeout=25).read().decode())
    if not d.get('success'):
        return None
    rows = []
    for r in (d.get('result') or {}).get('data') or []:
        try:
            rows.append({
                'date': r['DIM_DATE'][:10],
                'v92': round(float(r['V92']), 2),
                'v95': round(float(r['V95']), 2),
                'v0': round(float(r['V0']), 2),
                'zde92': r.get('ZDE92'),
            })
        except (KeyError, TypeError, ValueError):
            continue
    rows.reverse()  # 时间正序
    return rows


def sparkline(vals, width=50):
    n = len(vals)
    pts = vals if n <= width else [vals[int(i * n / width)] for i in range(width)]
    lo, hi = min(pts), max(pts)
    span = hi - lo or 1
    return ''.join(SPARK[min(7, int((v - lo) / span * 8))] for v in pts)


def analyze(rows, province, days):
    if not rows:
        return None
    v92 = [r['v92'] for r in rows]
    v95 = [r['v95'] for r in rows]
    v0 = [r['v0'] for r in rows]
    ups = sum(1 for r in rows if (r.get('zde92') or 0) > 0)
    downs = sum(1 for r in rows if (r.get('zde92') or 0) < 0)
    max_up = max(rows, key=lambda r: r.get('zde92') or 0)
    max_down = min(rows, key=lambda r: r.get('zde92') or 0)
    out = {'province': province, 'days': days, 'count': len(rows),
           'start_date': rows[0]['date'], 'end_date': rows[-1]['date'],
           'ups': ups, 'downs': downs,
           'max_up': {'date': max_up['date'], 'value': max_up.get('zde92')},
           'max_down': {'date': max_down['date'], 'value': max_down.get('zde92')}}
    for key, vals in (('92#', v92), ('95#', v95), ('0#', v0)):
        out[key] = {'start': vals[0], 'end': vals[-1],
                    'change': round(vals[-1] - vals[0], 2),
                    'pct': round((vals[-1] - vals[0]) / vals[0] * 100, 2),
                    'hi': max(vals), 'lo': min(vals),
                    'hi_date': rows[vals.index(max(vals))]['date'],
                    'lo_date': rows[vals.index(min(vals))]['date']}
    out['spark'] = sparkline(v92)
    out['records'] = rows
    return out


def make_chart(a, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.font_manager as fm
    from datetime import datetime as dt
    try:
        fm.fontManager.addfont('/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc')
        plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']
    except Exception:
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    recs = a['records']
    dates = [dt.strptime(r['date'], '%Y-%m-%d') for r in recs]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(dates, [r['v92'] for r in recs], 'o-', color='#C0392B', lw=2, label='92#汽油')
    ax.plot(dates, [r['v95'] for r in recs], 's-', color='#E67E22', lw=1.6, label='95#汽油')
    ax.plot(dates, [r['v0'] for r in recs], '^-', color='#2C3E50', lw=1.6, label='0#柴油')
    for x, r in zip(dates, recs):
        ax.annotate(f"{r['v92']:.2f}", (x, r['v92']), textcoords='offset points',
                    xytext=(0, 8), ha='center', fontsize=8, color='#C0392B')
    ax.set_title(title, fontsize=13)
    ax.set_ylabel('元/升')
    ax.grid(alpha=.3, ls='--')
    ax.legend()
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.savefig(CHART_PATH, dpi=150)
    plt.close(fig)
    return CHART_PATH


def main():
    args = sys.argv[1:]
    if '-h' in args or '--help' in args:
        print(__doc__)
        return
    days, fmt, chart, province = 183, 'text', False, '上海'
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--days' and i + 1 < len(args):
            days = int(args[i + 1]); i += 2
        elif a == '--format' and i + 1 < len(args):
            fmt = args[i + 1]; i += 2
        elif a == '--chart':
            chart = True; i += 1
        elif not a.startswith('-') and not a.isdigit():
            province = a; i += 1
        else:
            i += 1

    cutoff = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    rows = fetch(province)
    if not rows:
        sys.exit(f'未找到「{province}」的油价数据，请检查省份名（如：江西/上海/广东）')
    rows = [r for r in rows if r['date'] >= cutoff]
    a = analyze(rows, province, days)
    if not a:
        sys.exit('该时间段无调价记录')

    if fmt == 'json':
        print(json.dumps(a, ensure_ascii=False, indent=1))
        return

    print(f"=== {province} 近 {days} 天油价（{a['start_date']} → {a['end_date']}，共 {a['count']} 次调价）===")
    for k in ('92#', '95#', '0#'):
        s = a[k]
        print(f"\n{k}汽油" if k != '0#' else "\n0#柴油")
        print(f"  {s['start']:.2f} → {s['end']:.2f} 元/升  变化 {s['change']:+.2f}（{s['pct']:+.2f}%）")
        print(f"  区间 {s['lo']:.2f}（{s['lo_date']}）~ {s['hi']:.2f}（{s['hi_date']}）")
    print(f"\n调价次数: {a['count']}  上调 {a['ups']} 次 / 下调 {a['downs']} 次")
    print(f"最大上调 {a['max_up']['value']:+.2f}（{a['max_up']['date']}）  "
          f"最大下调 {a['max_down']['value']:+.2f}（{a['max_down']['date']}）")
    print(f"92# 走势: {a['spark']}")

    print(f"\n{'日期':12s}{'92#':>7s}{'95#':>7s}{'0#':>7s}{'92#涨跌':>8s}")
    for r in rows:
        z = r.get('zde92')
        print(f"{r['date']:12s}{r['v92']:>7.2f}{r['v95']:>7.2f}{r['v0']:>7.2f}"
              f"{(f'{z:+.2f}' if z is not None else '—'):>8s}")

    if chart:
        p = make_chart(a, f"{province}油价近 {days} 天走势")
        print(f'\n📈 走势图已生成: {p}')


if __name__ == '__main__':
    main()
