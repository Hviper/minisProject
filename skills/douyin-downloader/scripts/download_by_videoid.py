#!/usr/bin/env python3
"""抖音无水印下载 v2：支持两种入口，均为直连、无水印。

为什么需要这个脚本（2026-11 抖音改版现状）：
- 老 parse_douyin.py 依赖分享页 HTML 内嵌的 window._ROUTER_DATA.videoInfoRes，
  该字段已被抖音移除（仅剩 SSR 外壳，无播放地址）。
- 抖音 Web API（aweme/detail、iteminfo）现在要求 a_bogus / uifid 浏览器签名，
  纯 Python 请求一律返回 403/「Url does not match」。
- playwm -> play 的老去水印替换法已失效：/play/ 接口返回 404。

可用通道（脚本支持两种）：
  A. 资源 id 通道：视频真实资源 id（v0d00...）来自页面 <video>.currentSrc，
     真实播放地址走 aweme.snssdk.com / api.amemv.com / m.douyin.com 的
     /aweme/v1/play/?video_id=v0d00...&ratio=1080p&line=0
     此接口不带 playwm 前缀 => 天然无水印。
     —— 适用于移动端分享页（m.douyin.com/share/video/<id>）能正常渲染的情况。
  B. 直链通道：桌面端（www.douyin.com/video/<id>）页面有时不暴露 v0d00，
     而是直接内嵌 douyinvod.com 的长签名播放链。把该链接原样传进来即可。
     —— 签名有时效，拿到后需尽快下载。

用法：
  # 通道 A（视频资源 id）
  python3 download_by_videoid.py --id "v0d00fg10000db67j47og65ubspa7ed0" -o out.mp4 [-r 1080p]

  # 通道 B（页面里拿到的 douyinvod 直链）
  python3 download_by_videoid.py --url "https://v26-web.douyinvod.com/.../video/tos/..." -o out.mp4

  # 兼容旧位置参数：第一个参数若以 v0d00 开头则当 id，以 http 开头则当 url
  python3 download_by_videoid.py "<id或url>" "<output.mp4>"
"""
import sys
import os
import json
import argparse
import requests

UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) '
      'AppleWebKit/605.1.15 (KHTML, like Gecko) EdgiOS/121.0.2277.107 '
      'Version/17.0 Mobile/15E148 Safari/604.1')
PC_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
         'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15')

HOSTS = ['aweme.snssdk.com', 'api.amemv.com', 'm.douyin.com']
RATIOS = ['1080p', '720p', '540p']


def _save_stream(r, output):
    total = int(r.headers.get('Content-Length') or 0)
    done = 0
    with open(output, 'wb') as f:
        for chunk in r.iter_content(262144):
            if not chunk:
                continue
            f.write(chunk)
            done += len(chunk)
    if done < 1024:
        try:
            os.remove(output)
        except OSError:
            pass
        return 0
    return done


def download_by_id(video_id, output, pref_ratio='1080p'):
    """通道 A：用 v0d00... 资源 id 走 play 接口（无水印）。"""
    last_err = None
    ratios = [pref_ratio] + [r for r in RATIOS if r != pref_ratio]
    for host in HOSTS:
        for ratio in ratios:
            for line in (0, 1):
                url = (f'https://{host}/aweme/v1/play/?video_id={video_id}'
                       f'&ratio={ratio}&line={line}')
                try:
                    r = requests.get(url, headers={'User-Agent': UA,
                                                   'Referer': 'https://m.douyin.com/'},
                                     timeout=180, stream=True, allow_redirects=True)
                    ctype = r.headers.get('Content-Type', '')
                    if r.status_code == 200 and 'mp4' in ctype:
                        n = _save_stream(r, output)
                        if n:
                            return {'status': 'success', 'path': output,
                                    'channel': 'id', 'host': host,
                                    'ratio': ratio, 'bytes': n}
                        last_err = f'空文件({host},{ratio},L{line})'
                        continue
                    r.close()
                    last_err = f'HTTP {r.status_code} {ctype} ({host},{ratio},L{line})'
                except Exception as e:
                    last_err = f'{type(e).__name__}: {e} ({host},{ratio},L{line})'
    return {'status': 'error', 'error': last_err or '未知失败'}


def download_by_url(url, output, referer='https://www.douyin.com/'):
    """通道 B：直接下载页面里拿到的播放直链（douyinvod / snssdk 等）。"""
    for ua in (PC_UA, UA):
        try:
            r = requests.get(url, headers={'User-Agent': ua, 'Referer': referer},
                             timeout=600, stream=True, allow_redirects=True)
            ctype = r.headers.get('Content-Type', '')
            if r.status_code == 200 and 'mp4' in ctype:
                n = _save_stream(r, output)
                if n:
                    return {'status': 'success', 'path': output,
                            'channel': 'url', 'bytes': n,
                            'final_url': r.url}
                return {'status': 'error', 'error': '空文件'}
            r.close()
            last = f'HTTP {r.status_code} {ctype}'
        except Exception as e:
            last = f'{type(e).__name__}: {e}'
    return {'status': 'error', 'error': last}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('first', nargs='?', help='video_id 或播放直链')
    ap.add_argument('second', nargs='?', help='输出路径（兼容位置参数）')
    ap.add_argument('--id', dest='vid')
    ap.add_argument('--url', dest='durl')
    ap.add_argument('-o', '--output')
    ap.add_argument('-r', '--ratio', default='1080p')
    ap.add_argument('--referer', default='https://www.douyin.com/')
    args = ap.parse_args()

    vid, durl, out = args.vid, args.durl, args.output
    if args.first:
        if args.first.startswith('http'):
            durl = durl or args.first
        else:
            vid = vid or args.first
    if args.second and not out:
        out = args.second
    if not out:
        print(json.dumps({'status': 'error', 'error': '缺少输出路径 -o'}, ensure_ascii=False))
        sys.exit(2)

    if durl:
        res = download_by_url(durl, out, args.referer)
    elif vid:
        res = download_by_id(vid, out, args.ratio)
    else:
        print(json.dumps({'status': 'error',
                          'error': '需提供 --id 或 --url（或位置参数）'},
                         ensure_ascii=False, indent=2))
        sys.exit(2)

    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res.get('status') == 'success' else 1)


if __name__ == '__main__':
    main()
