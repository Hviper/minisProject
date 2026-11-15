---
name: wechat-channels-downloader
description: Download WeChat Channels (微信视频号) videos from share links https://weixin.qq.com/sph/xxx as MP4. Trigger when user shares a 视频号 link or asks to download/save 视频号 video. 免登录，纯 Python 无第三方依赖.
---

# 微信视频号下载器 (WeChat Channels Downloader)

## 触发条件

用户分享 `https://weixin.qq.com/sph/<id>` 链接（来自微信「视频号」的分享卡片/复制链接），要求下载视频。

## 快速使用

```sh
# 下载（默认 h264，保存为 wx_video_<id>.mp4）
python3 /var/minis/skills/wechat-channels-downloader/scripts/download_wx_video.py "https://weixin.qq.com/sph/XXXX"

# 指定输出路径 / h265 / 仅看元信息
python3 .../download_wx_video.py "链接" -o /var/minis/workspace/out.mp4
python3 .../download_wx_video.py "链接" --quality h265
python3 .../download_wx_video.py "链接" --info
```

## 原理（2026-11-15 实测验证）

**通道 1（默认，免登录）**：`POST https://v.mtotech.com/api/resolve`，body `{"url":"https://weixin.qq.com/sph/<id>","quality":"h264"}`。返回：
- `author` / `description` / `cover_url` / `media_type`（4=普通视频）
- `h264_url` / `h265_url`：**带签名的 `finder.video.qq.com` 短时效直链**，拿到后必须立即下载
- 下载时带 `Referer: https://channels.weixin.qq.com/`（实测不加也能下，加上保险）

**通道 2（备用，需元宝 Cookie）**：[QinGeneral/wx-downloader](https://github.com/QinGeneral/wx-downloader) 的方案——用腾讯元宝（yuanbao.tencent.com）网页版登录态（hy_user/hy_token Cookie + 少量 x-* header）调 `yuanbao.tencent.com/api/weixin/get_parse_result` 换取 finder-preview 的 token/eid，第二步 `channels.weixin.qq.com/finder-preview/api/feed/get_feed_info` **无需登录**。通道 1 失效时的升级路径，源码已调研（/tmp/wxsurvey 有 clone，需 playwright 登录元宝拿 Cookie，iSH 可用 minis-browser-use 替代）。

## 已验证 / 限制

- ✅ 2026-11-15 实测 2 例全通过：① 720×960 宣传片；② 720×1304 舞蹈短视频（8.4s/683KB），解析+下载+解码+抽帧均正常，无水印
- ⚠️ 仅支持普通视频（mediaType=4），**不支持图集、直播、公众号文章**
- ⚠️ 签名直链短时效，解析后立即下载；下载失败重新解析一次即可
- ⚠️ 第三方接口（mtotech.com），勿用于私密/敏感内容；仅下载有权限保存的内容
- ⚠️ 链接格式仅 `weixin.qq.com/sph/`；微信内部短口令/口令暗语不支持

## 排坑

- 下载校验失败（非 MP4）= 签名过期，重新跑一次解析
- 竖屏视频若出现人物横躺 90°（tkhd matrix 是 identity 且无 rotation 标记），是转码管线把像素旋转存储了，用 `ffmpeg -vf transpose=2` 转正（参考 douyin-downloader 同款经验；本技能两例均无此问题）
- 抽帧验证：`ffmpeg -ss 1 -i x.mp4 -frames:v 1 f.jpg`（iSH 里 ffprobe 带 `-v error` 会静默失败，用 `ffmpeg -i x.mp4 -f null /dev/null` 验证完整性）

## 参考项目

| 项目 | 方案 | 备注 |
|---|---|---|
| huangzongjingziliu-png/wechat-video-downloader-skill | mtotech 第三方解析（本技能同源） | 4★ |
| QinGeneral/wx-downloader | 元宝登录解析，PyPI `wx-downloader` | 79★，最活跃 |
| hekmon8/wx-channels-download-skill | 包装 ltaoo/wx_channels_download | 需装证书+系统代理，桌面端方案，iSH 不适用 |
| ltaoo/wx_channels_download | 解密 .tps 流（desktop capture） | 需桌面微信，不适用 |
