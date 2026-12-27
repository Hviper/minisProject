---
name: douyin-downloader
description: Download Douyin (TikTok) videos from share links. Parse Douyin share text and links, download watermark-free videos, and transcribe audio to text using Volcano Engine ASR (Doubao Speech). Uses Python for iSH compatibility.
---

# Douyin Video Downloader

Parse Douyin share links and download videos without watermarks.

> **Note**: The original version used Node.js. Because of iSH environment limitations, it has been converted to Python.
>
> **⚠️ 2026-11 重要变更（抖音改版）**：老流程已失效，见下方「修正流程」。

## 现状与失效原因（2026-11）

- 老 `parse_douyin.py` 依赖分享页 HTML 内嵌的 `window._ROUTER_DATA.loaderData.video_(id)/page.videoInfoRes`，**该字段已被抖音移除**（页面只剩 SSR 外壳，无播放地址）。
- 抖音 Web API（`aweme/v1/web/aweme/detail`、`web/api/v2/aweme/iteminfo`）现在强制要求浏览器签名（`a_bogus` / `uifid`），纯 Python 请求返回 `403 Blocked by ArgusSecurityPlugin` 或 `Url does not match`。
- 老去水印手法 `playwm` → `play` 替换已失效：`/aweme/v1/play/` 接口（带 `playwm` 前缀）返回 200 但有水印，去水印的 `/play/` 接口直接 404。
- **yt-dlp 也不可用**：抖音抽取器报 `Fresh cookies (not necessarily logged in) are needed`，且 iSH 下卡死的进程 SIGKILL 难以送达，不推荐走 yt-dlp。

## 修正流程（亲测可用，双通道）

核心思路：**浏览器渲染页面 → 提取播放地址 → 直连下载**。抖音页面有两种形态，对应两条通道，脚本都支持：

| 通道 | 适用情况 | 提取方式 | 地址形态 |
|---|---|---|---|
| **A. 资源 id** | 移动分享页能正常渲染 | `<video>.currentSrc` 里的 `video_id=v0d00...` | `aweme.snssdk.com/aweme/v1/play/?video_id=v0d00...` |
| **B. 直链** | 桌面页（www.douyin.com）不暴露 v0d00 | 页面 HTML 里的 `douyinvod.com/.../video/tos/...` 长链 | 原样传入下载 |

> 两条通道拿到的都是**无水印**源（A 走不带 playwm 的接口；B 是桌面播放器用的原始流）。

### Step 0：环境依赖

```bash
apk add --no-cache ffmpeg
```

### Step 1：浏览器打开视频页

**⚠️ 坑：`navigate` 直接开 `v.douyin.com/<短码>` 或 `www.douyin.com/video/<id>` 可能报错**
`Blocked navigation to snssdk1128:// — only http(s) and minis:// are allowed`
（抖音给页面下发 App scheme 跳转，被浏览器安全策略拦下）。

**解决办法（按顺序试）：**

1. **先开首页建会话**：`navigate https://www.douyin.com/` → 再 `navigate https://www.douyin.com/video/<数字id>`。
2. **换 iesdouyin 分享页入口**（实测最稳）：
   `navigate https://www.iesdouyin.com/share/video/<数字id>`
   虽然会跳到 www.douyin.com，但能完整渲染出视频页。
3. 桌面/移动 UA 都可以；必要时 `set_user_agent desktop_safari`。
4. 短码转数字 id 用 Python 跟随重定向：
   ```python
   r = requests.get("https://v.douyin.com/<短码>/", headers={"User-Agent": UA}, allow_redirects=True)
   # r.url 里 re.search(r'video[_/](\d{15,25})', r.url) 即数字 id
   ```

### Step 2：提取播放地址（execute_js）

```js
// 通道 A：读 video 元素
const v = document.querySelector('video');
const src = (v && (v.currentSrc || v.src)) || '';
const idm = src.match(/video_id=(v0d00[0-9a-z]+)/);

// 通道 B：扫页面里的 douyinvod 直链
const html = document.documentElement.outerHTML;
const vod = [...new Set(html.match(/https?:\/\/[^"'\\\s]*douyinvod\.com[^"'\\\s]*/g) || [])]
  .map(u => u.replace(/&amp;/g, '&'));

return { videoId: idm ? idm[1] : null, douyinvod: vod };
```

- 拿到 `videoId` → 走通道 A
- 只有 `douyinvod` → 走通道 B（取第一个即可；链接带签名，**尽快下载**，会过期）

### Step 3：下载

```bash
# 通道 A
python3 scripts/download_by_videoid.py --id "<v0d00...>" -o out.mp4 -r 1080p

# 通道 B（注意引号，URL 含 & 需整体加引号）
python3 scripts/download_by_videoid.py --url "<douyinvod长链>" -o out.mp4
```

脚本 A 通道会自动遍历 `aweme.snssdk.com` / `api.amemv.com` / `m.douyin.com` × 1080p/720p/540p × line 0/1，命中第一个 `200 + video/mp4`。

### Step 4：验证

```bash
ffprobe -v error -show_entries stream=width,height -of csv=p=0 out.mp4
ffmpeg -ss 2 -i out.mp4 -frames:v 1 f.jpg   # read_image 看左上角无抖音 logo
```

## 转录字幕（可选，需火山引擎 KEY）

见下方 Transcription 章节（脚本 `transcribe_audio.py` 未变，需 `VOLC_APP_KEY` / `VOLC_ACCESS_KEY`）。

## Dependencies

- Python 3
- requests library (`pip3 install requests`)

### Environment Variables (Transcription Feature)

- `VOLC_APP_KEY` - Volcano Engine App Key
- `VOLC_ACCESS_KEY` - Volcano Engine Access Key

## Workflow

### 1. Parse Share Link

When the user provides Douyin share text or a link, extract the video metadata:

```bash
python3 scripts/parse_douyin.py "<share text or link>"
```

**Input examples:**
- Full share text: `7.43 FuL:/ You know what? It really is pretty nice. https://v.douyin.com/iFDbjn2M/ Copy this link...`
- Just the URL: `https://v.douyin.com/iFDbjn2M/`

**Output (JSON):**
```json
{
  "video_id": "7445842287652441376",
  "title": "You_know_what_It_really_is_pretty_nice",
  "download_url": "https://...play.../video/...",
  "raw_url": "https://...playwm.../video/...",
  "share_url": "https://v.douyin.com/iFDbjn2M/",
  "redirected_url": "https://www.iesdouyin.com/share/video/7445842287652441376",
  "iesdouyin_url": "https://www.iesdouyin.com/share/video/7445842287652441376"
}
```

**Key fields:**
- `download_url` - Watermark-free version (`playwm` to `play`)
- `title` - Sanitized video description, safe for filenames
- `video_id` - Unique video identifier

### 2. Download Video

Use the `download_url` from step 1:

```bash
python3 scripts/download_video.py "<download_url>" "<output_path>"
```

**Example:**
```bash
python3 scripts/download_video.py "https://aweme.snssdk.com/aweme/v1/play/?video_id=..." "./downloads/You_know_what_It_really_is_pretty_nice.mp4"
```

**Output:**
```json
{
  "status": "success",
  "path": "./downloads/You_know_what_It_really_is_pretty_nice.mp4"
}
```

Progress is written to stderr during download.

### 3. Transcribe Audio

Transcribe audio or video to text using Volcano Engine ASR (Doubao Speech):

```bash
python3 scripts/transcribe_audio.py "<audio_or_video_file>" --app-key "$VOLC_APP_KEY" --access-key "$VOLC_ACCESS_KEY"
```

**Parameters:**
- `--app-key` - Volcano Engine App Key (required, or set the `VOLC_APP_KEY` environment variable)
- `--access-key` - Volcano Engine Access Key (required, or set the `VOLC_ACCESS_KEY` environment variable)
- `--resource-id` - Resource ID: `volc.bigasr.auc_turbo` (flash) or `volc.seedasr.auc` (standard)
- `--mode` - Mode: `auto` | `flash` | `standard` (default: `auto`)
- `--out` - Output JSON file path (optional)
- `--text-out` - Output text file path (optional)

**Example:**
```bash
# Using env vars
export VOLC_APP_KEY="your_app_key"
export VOLC_ACCESS_KEY="your_access_key"
python3 scripts/transcribe_audio.py "./downloads/video.mp4" --mode flash

# Or inline
python3 scripts/transcribe_audio.py "./downloads/video.mp4" \
  --app-key "your_app_key" \
  --access-key "your_access_key" \
  --resource-id "volc.bigasr.auc_turbo" \
  --mode flash \
  --text-out "./downloads/transcript.txt"
```

**Output (JSON):**
```json
{
  "status": "success",
  "mode": "flash",
  "result_text": "When you feel that fate has been unfair to you, you might want to listen to what Tong Guowei said to Long Keduo...",
  "result": { ... }
}
```

**Getting API credentials:**
1. Visit the [Volcano Engine Console](https://console.volcengine.com/speech/new/overview)
2. Create a speech recognition (ASR) application
3. Get the App Key and Access Key from the application settings

## Complete Example

```bash
# 短码 → 数字 id
python3 -c "
import requests,re
UA='Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1'
r=requests.get('https://v.douyin.com/<短码>/',headers={'User-Agent':UA},allow_redirects=True)
print(re.search(r'video[_/](\d{15,25})',r.url).group(1))"
# → 7707257961332215091

# 浏览器 navigate https://www.iesdouyin.com/share/video/7707257961332215091
# execute_js 提取 → 得到 videoId 或 douyinvod 直链

# 下载（二选一）
python3 scripts/download_by_videoid.py --id "v0d00..." -o out.mp4
python3 scripts/download_by_videoid.py --url "https://v26-web.douyinvod.com/..." -o out.mp4
```

## Notes

- **真正的「无水印」靠的是不走 playwm 接口**：`aweme.snssdk.com/aweme/v1/play/?video_id=v0d00...` 与桌面 `douyinvod` 直链返回的都是无水印源；老的 `playwm`→`play` 字符替换法在 2026-11 已 404 失效。
- **video_id 是 `v0d00` 开头的资源 id，不是分享链接里的数字 id**。
- **纯 Python 拿不到 video_id**：分享页是 SPA，HTML 不含 `v0d00...`，必须经浏览器渲染。
- **桌面页往往没有 v0d00**：改用 `douyinvod` 直链通道。
- **Filename**: 用短文件名（拼音/英文），长文件名+URL 编码会破坏 `minis://` 预览。

## Error Handling

| 现象 | 原因 / 对策 |
|---|---|
| `无法从 window._ROUTER_DATA.loaderData 中定位 videoInfoRes` | 抖音改版，老 parse 脚本失效 → 用浏览器 + 本流程 |
| `Blocked navigation to snssdk1128://` | 抖音下发 App 跳转被拦 → 先开 `www.douyin.com` 首页，或改用 `iesdouyin.com/share/video/<id>` 入口 |
| `Fresh cookies (not necessarily logged in) are needed` | yt-dlp 报错，本流程不依赖 yt-dlp |
| `HTTP 404 text/html`（play 接口） | 老去水印法失效，确保用不带 `playwm` 的接口 |
| 直链下载 403/403 html | douyinvod 签名过期 → 回浏览器重新执行 Step 2 取新链 |
| 页面 `<video>.src` 是 `uuu_265.mp4` 占位 | 真实流尚未注入 → 等 DOM stable 再读，或改走页面 HTML 扫 douyinvod |

---

## 经验沉淀（踩坑记录，2026-11，两个真实案例）

**案例 1**（瞿亚军_ 竖屏 46s）：`www.douyin.com/video/<id>` 直接可开 → `<video>.src` 含 `v0d00fg...` → 通道 A 成功，1080×1920 无水印。

**案例 2**（一湘电影《功夫》解析 横屏 13m30s）：同一入口触发 `snssdk1128://` 拦截 → 改用 `https://www.iesdouyin.com/share/video/<id>` 成功渲染 → 页面无 `v0d00`，但 HTML 内有两条 `douyinvod.com/.../video/tos/...` 长链 → 通道 B 成功，1920×1080 无水印（169MB）。

**结论：**
1. 抖音反爬持续升级：分享页 SSR 数据已移除、Web API 强制 `a_bogus`/`uifid` 签名。**唯一稳定路径是浏览器渲染 + 页面内直链/资源 id**。
2. **必须准备两条通道**，因为抖音对不同账号/视频类型返回不同页面形态（有的暴露 v0d00，有的只给 douyinvod）。
3. **App scheme 拦截是高频坑**：`v.douyin.com` 短链与部分视频页会下发 `snssdk1128://` 跳转导致 navigate 失败。绕行：先开首页建会话，或走 `iesdouyin.com/share/video/<id>`。
4. 竖屏（1080×1920）与横屏（1920×1080）都验证过，脚本对两种都有效。
5. iSH 僵尸进程 `kill -9` 无效时（状态 RW 不退），多半卡在内核网络 I/O，只能等回收/重启。

When errors occur, scripts return JSON with `{ "status": "error", "error": "<message>" }` on stderr and exit with code 1.
