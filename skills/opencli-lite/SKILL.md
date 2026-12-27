---
name: opencli-lite
description: >
  轻量数据接口技能（零依赖纯 Python 标准库）：12306 车次余票、加密货币行情、技术社区热榜
  （Hacker News / V2EX）、天气、每日早报与微博/知乎/百度/抖音热搜、金价油价汇率、黄历、
  历史今天、翻译、电影热映与影院票价、快递物流、IP 归属地、空气质量。
  当用户要求查火车票、查币价、看热榜、查天气、看早报/热搜、查金价油价汇率、查电影票、
  查快递、查黄历/历史今天时使用。
---

# opencli-lite

零依赖（仅 Python 标准库），脚本在 `scripts/`，直接用 `python3 <脚本>` 调用。所有数据来自公开免费 API，无需 key、无常驻进程。

## 🚄 12306 车次余票 — `rail12306.py`
```sh
python3 scripts/rail12306.py 北京 上海 2026-11-16
python3 scripts/rail12306.py 北京南 上海虹桥 2026-11-16 --limit 10
python3 scripts/rail12306.py 上海 杭州 2026-11-16 --format json
```
- 站名支持：中文名（北京）、电报码（BJP）、拼音（beijing/beijingnan）
- 返回：车次、出发/到达、历时、二等/一等/商务余票
- 原理：匿名会话 Cookie + `leftTicket/queryG`（端点自动轮转），无需登录

## 📰 资讯/生活数据 — `news.py`（60s API）
```sh
python3 scripts/news.py daily                     # 每日 60 秒早报
python3 scripts/news.py hot                       # 微博/知乎/百度/抖音/B站 热搜（串行+限速）
python3 scripts/news.py hot weibo --limit 10      # 单个平台
python3 scripts/news.py gold                      # 金价（含伦敦金/纽约金）
python3 scripts/news.py fuel 上海                  # 油价（支持省份名，覆盖 31 省市；默认北京）
python3 scripts/news.py rate                      # 汇率（USD/EUR/JPY/HKD/GBP/KRW 等）
python3 scripts/news.py lunar                     # 黄历：农历/节气/宜忌/星座
python3 scripts/news.py today --limit 5           # 历史上的今天
python3 scripts/news.py fanyi good morning        # 翻译（中英互译）
python3 scripts/news.py kfc                       # 疯狂星期四文案
python3 scripts/news.py moyu                      # 摸鱼日历（周末/假期倒计时）
python3 scripts/news.py epic                      # Epic 免费游戏
python3 scripts/news.py it --limit 5              # IT 新闻
python3 scripts/news.py ai --limit 5              # AI 新闻
```
- 60s 公共实例限流严格，脚本内置 1.6s 间隔 + 429 退避重试；批量抓多个热榜要等十几秒
- B站热榜上游偶尔 500，脚本会优雅提示

## 📈 金价趋势 — `gold_trend.py`（新浪财经日线）
```sh
python3 scripts/gold_trend.py                # 近 90 天趋势分析
python3 scripts/gold_trend.py 30             # 近 30 天
python3 scripts/gold_trend.py --days 180     # 近半年
python3 scripts/gold_trend.py --chart        # 同时生成走势图 /var/minis/workspace/gold_trend.png
```
- 同时分析伦敦金 XAU/USD（美元/盎司）和沪金主力 AU0（元/克）
- 输出：区间涨跌、最高/最低点、均价、最大回撤、日波动率、走势 sparkline、月度表现
- 用户问"金价走势/最近金价怎么样/该不该买金"时使用
- `--format json` 可拿机器可读结果

## 🛢 油价趋势 — `oil.py`（东方财富调价历史）
```sh
python3 scripts/oil.py               # 默认上海，近半年
python3 scripts/oil.py 江西          # 指定省份（31 省市中文名）
python3 scripts/oil.py 江西 --days 90
python3 scripts/oil.py 江西 --chart  # 生成走势图 /var/minis/workspace/oil_trend.png
```
- 输出：92#/95#/0# 柴油的半年前后对比、区间高低点、调价次数（上调/下调）、最大单次涨跌、走势 sparkline、逐次调价明细
- 用户问"油价走势/最近油价/加油便宜了吗"时使用
- 数据源：东方财富「各地油价调整历史」（`RPTA_WEB_YJ_JH`），覆盖 31 省市，最早到 2016 年

## 🎬 电影热映/影院 — `movie.py`（猫眼）
```sh
python3 scripts/movie.py hot                      # 正在热映（片名/猫眼评分/上映日期）
python3 scripts/movie.py cinemas 上海 --limit 10   # 影院+最低票价
python3 scripts/movie.py cinemas 1                # 也支持数字 cityId（1=北京）
```
- 已收录 30 个常用城市名 ↔ 猫眼 cityId
- 数据源：猫眼移动端公开接口，无需 key

## 🪙 加密货币 — `coins.py`（CoinGecko）
```sh
python3 scripts/coins.py top --limit 10
python3 scripts/coins.py price bitcoin ethereum
python3 scripts/coins.py trending
```

## 📰 技术社区热榜 — `hot.py`（HN + V2EX 官方 API）
```sh
python3 scripts/hot.py hn --limit 15
python3 scripts/hot.py v2ex --limit 15
python3 scripts/hot.py all --limit 10
```

## 🌤 天气 — `weather.py`（Open-Meteo）
```sh
python3 scripts/weather.py 上海
python3 scripts/weather.py 北京 --days 5
```

## 📦 生活查询 — `life.py`
```sh
python3 scripts/life.py express zhongtong 75316154763822   # 快递100 物流轨迹
python3 scripts/life.py ip                                 # 本机出口 IP 归属地
python3 scripts/life.py air 上海                           # 空气质量 PM2.5/AQI
```
- 快递公司代码：`zhongtong`(中通) `yuantong`(圆通) `shunfeng`(顺丰) `yunda`(韵达) `youzhengguonei`(邮政) `jd`(京东) `ems` 等
- 部分快递公司需要收件人手机号，作为第三个参数传入

## 输出约定

- 默认人类可读文本；`--format json` 输出机器可读 JSON（`{"ok": true, "data": ...}`）
- 失败时退出码非 0，stderr 输出原因
- 网络异常时按 GLOBAL.md：`source /etc/profile.d/singbox-proxy.sh` 或用 `-x http://127.0.0.1:7891`

## 注意事项

- 12306 站名表缓存 7 天于 `scripts/.cache/`，过期自动刷新
- CoinGecko 免费接口限频（约 10-30 次/分钟），脚本内置重试
- 60s 接口限流最严（连续请求易 429），脚本已做间隔保护
- 所有命令都是只读，无写操作
- `gold_trend.py --chart` 需要 matplotlib（已安装，中文字体 wqy-zenhei 已配）

## 扩展方向（需要时再装，不要预装）

| 需求 | 方案 |
|---|---|
| A股/港股/美股/基金/期货 行情财报 | `pip install akshare`（★23k，最全中文金融数据） |
| 美股/ETF 历史数据 | `pip install yfinance` |
| 100+ 加密交易所统一接口/交易 | `pip install ccxt` |
| arXiv 论文 | `pip install arxiv` 或直接调 `export.arxiv.org/api/query` |
| PubMed 文献 | `pip install biopython`（Entrez） |
| Semantic Scholar | `pip install semanticscholar` |
| Wikipedia | `pip install wikipedia` |
| 航班动态 | 无免费公开 API；用内置浏览器打开飞常准/航旅纵横页面查询 |
| 演唱会/演出 | 用内置浏览器打开大麦/豆瓣同城查询（大麦 API 需登录+签名，已评估不值得部署） |
| 多站热榜聚合 | 60s 已覆盖主要平台；NewsNow 公共实例不稳定，不推荐 |
