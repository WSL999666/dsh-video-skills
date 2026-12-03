---
name: video-content-extraction
description: 当视频平台的内容层接口(字幕、AI总结、正文)被登录墙/付费墙挡住、视频流抽帧又是加密占位图时,改用公开的关键帧雪碧图(videoshot)接口把视频转成图片序列,逐帧读取画面烧录的文字(插件名标签/字幕/PPT),提取内容清单。适用于B站教程视频总结、插件清单提取、课程知识点整理。触发:用户给视频链接要求总结/列清单,但字幕需登录或AI总结403。
---

# 视频内容提取:关键帧雪碧图旁路法

## 概览

用户给视频链接要求"总结讲了什么/列个清单"时,直觉路径是抓字幕或 AI 总结。但主流平台(B站)把这两样都放在登录墙后,直接走会连续碰壁。此时最有效的不是继续撞内容接口,而是**降级到视觉证据层**:平台的关键帧/缩略图(sprite sheet)接口通常公开,而教程类视频的画面上往往烧录了插件名、标题卡、PPT 和字幕——这些就是可读取的一手证据。

核心洞察:**登录墙保护"内容 API",但一般不保护"衍生资产 API"**(雪碧图、封面、章节预览图)。画面本身就是第二证据源。

## 决策顺序(先快速失败,再降级)

按此顺序试探,每层失败即降级,不在单层反复重试:

1. **页面文本层** — `web_fetch` / `read_page` 抓视频页。能拿到标题、简介、评论。UP 主置顶评论常有"私信发 XX 领文档"等线索,先记下。
2. **字幕层** — `GET /x/player/v2?bvid=&cid=`,看 `need_login_subtitle` 和 `subtitles`。为空就放弃,别再找字幕。
3. **AI 总结层** — `GET /x/web-interface/view/conclusion/get?bvid=&cid=`,返回 -403 即放弃。
4. **视频流层** — `GET /x/player/playurl?bvid=&cid=&qn=16&fnval=0` 拿 mp4,用 PyAV(环境常自带 `av`)抽帧。**先抽一帧验真**:B站部分清晰度返回的是加密/占位帧,画面全白或全是水印图案,这种情况下整条路作废,立即降级。高清流分段下载还要校验 size 是否完整。
5. **关键帧旁路层(核心)** — videoshot 接口,见下。

## 命令与代码(B站 videoshot)

元数据与章节(拿 aid/cid,以及 `view_points` 定位目标章节秒数):
```
GET https://api.bilibili.com/x/web-interface/view?bvid=BVxxx
```

关键帧雪碧图(无需登录):
```
GET https://api.bilibili.com/x/player/videoshot?aid={aid}&cid={cid}&index=1
```
返回关键字段:
- `image`: 雪碧图 URL 数组(通常 6 张)
- `index`: 每格对应的秒数数组(常见步长 5~6 秒)
- `img_x_len` / `img_y_len`: 网格(通常 10×10)
- `img_x_size` / `img_y_size`: 单格像素(通常 480×270)

**配对规则**:第 i 格画面 = `index[i]` 秒。雪碧图按从左到右、从上到下排列,即 `格序号 = 图序号*100 + 格内序号`。

下载 + 切片 + 拼联系表:

```python
import requests, os
from PIL import Image, ImageDraw

HEADERS = {"Referer": "https://www.bilibili.com/", "User-Agent": "Mozilla/5.0"}
aid, cid = 117540671982699, 43235280963
r = requests.get(
    f"https://api.bilibili.com/x/player/videoshot?aid={aid}&cid={cid}&index=1",
    headers=HEADERS).json()["data"]
imgs, idx = r["image"], r["index"]
nx, ny = r["img_x_len"], r["img_y_len"]
sx, sy = r["img_x_size"], r["img_y_size"]

frames = []
for n, u in enumerate(imgs):
    p = f"shot-{n+1}.jpg"
    open(p, "wb").write(requests.get("https:" + u, headers=HEADERS).content)
    im = Image.open(p).convert("RGB")
    for j in range(nx * ny):
        i = n * nx * ny + j
        if i >= len(idx): break
        x, y = (j % nx) * sx, (j // nx) * sy
        frames.append((idx[i], im.crop((x, y, x + sx, y + sy))))

# 每 20 帧拼一张 5×4 联系表,带时间戳,便于批量 read_image
for b in range(0, len(frames), 20):
    sheet = Image.new("RGB", (5 * sx, 4 * (sy + 20)), "white")
    d = ImageDraw.Draw(sheet)
    for k, (t, img) in enumerate(frames[b:b+20]):
        x, y = (k % 5) * sx, (k // 5) * (sy + 20)
        sheet.paste(img, (x, y))
        d.text((x + 4, y + sy + 2), f"{t}s", fill="black")
    sheet.save(f"contact_{b//20+1}.jpg", quality=88)
```

然后用 `read_image` 逐批读联系表,直接读画面上的标签/字幕,只精读目标章节对应的秒数区间。

## 坑

- **付费/充电视频雪碧图不完整**:只覆盖预览部分(实测某 50 分钟视频只到 42:43),后面拿不到,要在产出里说明覆盖局限。
- **占位帧**:下载的视频流或雪碧图可能全是占位图,先抽一帧验真再批量,否则做无用功。
- **抽帧步长**:关键帧通常每 5~6 秒一张,快速切换的标题卡可能漏掉;关键段落可换 index 或结合评论区线索补。
- **字幕不等于清单**:教程类视频的插件名常出现在画面标签而非口播字幕里,所以视觉路径反而比字幕更准。
- **AI 总结接口 -403 是常态**,不要反复换 header 硬试,直接降级。

## 并行策略

卡在某一层时,用 `subagent` 并行探索不同路径(字幕接口 / 评论区 / 雪碧图),把完整背景和候选接口一起给它,谁先通谁产出。本次正是主代理卡在抽帧占位图时,子代理走 videoshot 路径拿到了包名级硬证据。

## 验证

产出必须是**具体名称(如包名级)而非泛泛的生态总结**。判据:能读出画面上的确切标签文字,并附时间戳与来源 URL;若只覆盖部分视频,明确写出未覆盖区间。

## 产出格式

清单表格(名称 / 作用 / 时间段)+ 目标章节定位 + 来源 URL + 覆盖局限说明。
