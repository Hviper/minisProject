#!/usr/bin/env python3
"""金价趋势分析 —— 伦敦金 XAU/USD + 沪金主力 AU0（新浪财经公开日线，免 key）。

命令:
  python3 gold_trend.py                  # 近 90 天，文字分析
  python3 gold_trend.py 30               # 近 30 天
  python3 gold_trend.py --days 180       # 近半年
  python3 gold_trend.py --chart          # 同时生成走势图到 /var/minis/workspace/gold_trend.png
  python3 gold_trend.py --format json    # 机器可读输出
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta

UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0 Safari/537.36'}

URLS = {
    'XAU': ('https://stock.finance.sina.com.cn/futures/api/jsonp.php/var%20_=/'
            'GlobalFuturesService.getGlobalFuturesDailyKLine?symbol=XAU'),
    'AU0': ('https://stock.finance.sina.com.cn/futures/api/jsonp.php/var%20_=/'
            'InnerFuturesNewService.getDailyKLine?symbol=AU0'),
}
CHART_PATH = '/var/minis/workspace/gold_trend.png'
SPARK = '▁▂▃▄▅▆▇█'


def fetch(key):
    req = urllib.request.Request(URLS[key], headers=UA)
    text = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'replace')
    m = re.search(r'\((\[.*\])\)', text, re.S)
    if not m:
        sys.exit(f'{key} 数据解析失败（接口可能变动）')
    rows = []
    for r in json.loads(m.group(1)):
        d = r.get('date') or r.get('d')
        c = r.get('close') or r.get('c')
        if not d or not c:
            continue
        try:
            rows.append({'date': d, 'close': float(c),
                         'high': float(r.get('high') or r.get('h') or c),
                         'low': float(r.get('low') or r.get('l') or c)})
        except ValueError:
            continue
    rows.sort(key=lambda x: x['date'])
    return rows


def analyze(rows, name, unit):
    first, last = rows[0], rows[-1]
    closes = [r['close'] for r in rows]
    chg = (last['close'] - first['close']) / first['close'] * 100
    hi = max(rows, key=lambda r: r['high'])
    lo = min(rows, key=lambda r: r['low'])
    avg = sum(closes) / len(closes)
    peak, mdd = 0, 0
    for c in closes:
        peak = max(peak, c)
        mdd = min(mdd, (c - peak) / peak * 100)
    rets = [(closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes))]
    vol = (sum((r - sum(rets) / len(rets)) ** 2 for r in rets) / len(rets)) ** 0.5 * 100 if rets else 0
    return {'name': name, 'unit': unit, 'start_date': first['date'], 'end_date': last['date'],
            'start': first['close'], 'end': last['close'], 'chg': chg,
            'hi': hi['high'], 'hi_date': hi['date'], 'lo': lo['low'], 'lo_date': lo['date'],
            'avg': avg, 'mdd': mdd, 'vol': vol, 'rows': rows}


def sparkline(closes, width=60):
    n = len(closes)
    pts = closes if n <= width else [closes[int(i * n / width)] for i in range(width)]
    lo, hi = min(pts), max(pts)
    span = hi - lo or 1
    return ''.join(SPARK[min(7, int((v - lo) / span * 8))] for v in pts)


def monthly(rows):
    mm = {}
    for r in rows:
        mm.setdefault(r['date'][:7], []).append(r['close'])
    out, prev = [], None
    for ym in sorted(mm):
        vals = mm[ym]
        avg = sum(vals) / len(vals)
        item = {'month': ym, 'avg': avg, 'min': min(vals), 'max': max(vals),
                'mom': ((avg - prev) / prev * 100) if prev else None}
        out.append(item)
        prev = avg
    return out


def make_chart(xau, au, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import matplotlib.font_manager as fm
    from datetime import datetime as dt
    try:
        fm.fontManager.addfont('/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc')
        plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']
    except Exception:
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    xd = [dt.strptime(r['date'], '%Y-%m-%d') for r in xau['rows']]
    yv = [r['close'] for r in xau['rows']]
    ad = [dt.strptime(r['date'], '%Y-%m-%d') for r in au['rows']]
    ya = [r['close'] for r in au['rows']]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True,
                                   gridspec_kw={'height_ratios': [1.4, 1]})
    ax1.plot(xd, yv, color='#C9A227', lw=2)
    ax1.fill_between(xd, yv, min(yv) * 0.99, alpha=0.15, color='#C9A227')
    ax1.set_ylabel('伦敦金 XAU (美元/盎司)')
    ax1.set_title(title, fontsize=13, pad=10)
    ax1.grid(alpha=0.25, ls='--')
    hi = max(zip(xd, yv), key=lambda t: t[1])
    lo = min(zip(xd, yv), key=lambda t: t[1])
    ax1.annotate(f'高点 {hi[1]:,.0f}', xy=hi, xytext=(10, 8), textcoords='offset points',
                 fontsize=9, color='#B22222')
    ax1.annotate(f'低点 {lo[1]:,.0f}', xy=lo, xytext=(10, -14), textcoords='offset points',
                 fontsize=9, color='#1E6B3A')
    ax1.scatter([hi[0], lo[0]], [hi[1], lo[1]], color=['#B22222', '#1E6B3A'], s=30, zorder=5)
    ax2.plot(ad, ya, color='#8B4513', lw=2)
    ax2.set_ylabel('沪金主力 AU0 (元/克)')
    ax2.grid(alpha=0.25, ls='--')
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
    ax2.set_xlabel('日期')
    plt.tight_layout()
    plt.savefig(CHART_PATH, dpi=150)
    plt.close(fig)
    return CHART_PATH


def main():
    args = sys.argv[1:]
    if '-h' in args or '--help' in args:
        print(__doc__)
        return
    days = 90
    fmt = 'text'
    chart = '--chart' in args
    if '--days' in args:
        try:
            days = int(args[args.index('--days') + 1])
        except (IndexError, ValueError):
            pass
    else:
        for a in args:
            if a.isdigit():
                days = int(a)
                break
    if '--format' in args:
        idx = args.index('--format')
        if idx + 1 < len(args):
            fmt = args[idx + 1]

    cutoff = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    xau = analyze([r for r in fetch('XAU') if r['date'] >= cutoff], '伦敦金现货 XAU/USD', '美元/盎司')
    au = analyze([r for r in fetch('AU0') if r['date'] >= cutoff], '沪金主力 AU0', '元/克')
    if not xau['rows'] or not au['rows']:
        sys.exit('数据为空，请检查网络或稍后重试')

    xau['monthly'] = monthly(xau['rows'])
    au['monthly'] = monthly(au['rows'])

    result = {'days': days, 'xau': {k: v for k, v in xau.items() if k != 'rows'},
              'au0': {k: v for k, v in au.items() if k != 'rows'}}

    if fmt == 'json':
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return

    print(f"=== 近 {days} 天金价趋势（截至 {datetime.now().strftime('%Y-%m-%d')}）===")
    for s in (xau, au):
        print(f"\n【{s['name']}】{s['start_date']} → {s['end_date']}，共 {len(s['rows'])} 个交易日")
        print(f"  期初 {s['start']:,.2f} → 期末 {s['end']:,.2f} {s['unit']}  涨跌 {s['chg']:+.2f}%")
        print(f"  区间最高 {s['hi']:,.2f}（{s['hi_date']}）  最低 {s['lo']:,.2f}（{s['lo_date']}）")
        print(f"  均价 {s['avg']:,.2f}  最大回撤 {s['mdd']:.2f}%  日波动率 {s['vol']:.2f}%")
        print(f"  走势: {sparkline([r['close'] for r in s['rows']])}")

    for s in (xau, au):
        print(f"\n{s['name']} 月度表现：")
        for m in s['monthly']:
            line = f"  {m['month']}: 均价 {m['avg']:,.2f}  区间 {m['min']:,.2f}~{m['max']:,.2f}"
            if m['mom'] is not None:
                line += f"  月均变化 {m['mom']:+.2f}%"
            print(line)

    if chart:
        path = make_chart(xau, au, f'近 {days} 天金价走势')
        print(f'\n📈 走势图已生成: {path}')


if __name__ == '__main__':
    main()
