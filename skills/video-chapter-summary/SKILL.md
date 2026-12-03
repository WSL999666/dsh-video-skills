---
name: video-chapter-summary
description: 对一个视频链接自动做「按章节总结」：用 B 站公开的关键帧雪碧图(videoshot)接口绕开字幕/AI总结登录墙，运行脚本一键生成章节联系表与总结底稿，再逐章读图写出章节级总结。触发：用户给视频链接要求按章节总结、整片总结、生成章节笔记；尤其当字幕需登录或AI总结403时。配套基础方法见 video-content-extraction。
---

# 视频章节级自动总结(增强版)

## 概览

这是 `video-content-extraction`(关键帧雪碧图旁路法)的章节级增强版。基础方法解决"字幕/AI总结被登录墙挡住时怎么拿到画面证据";本 skill 解决"如何把一个视频**自动按章节**拆解并总结出章节级笔记"。

核心:**脚本把"视频→按章图片"全自动,agent 逐章读图写总结**。视觉信息由模型读图理解,脚本不硬 OCR。

## 前置:为何走这条路

B站字幕 `/x/player/v2` 常返回 `need_login_subtitle:true`,AI 总结 `/x/web-interface/view/conclusion/get` 返回 -403,mp4 流抽帧是加密占位图。而公开的关键帧雪碧图接口 `/x/player/videoshot` 无需登录,且教程视频画面烧录了标题卡/插件名标签/字幕/PPT——画面就是一手证据。详见 `video-content-extraction`。

## 一键脚本

脚本:`E:\AAA\video_chapter_summary.py`(仅依赖标准库 + Pillow,可复制到任意位置)。

```bash
python video_chapter_summary.py "BV1REx46NEc4" -o ./chapters_out
# 或传 URL;可调参数
python video_chapter_summary.py "https://www.bilibili.com/video/BV1REx46NEc4" \
    --cols 5 --rows 4 --max-per-chapter 40 --chapter-sec 300
```

脚本内部流程:
1. `view?bvid=` 取元数据(aid/cid/duration/title)。
2. `player/v2` 取 `view_points` 作为官方章节;无章节则按 `--chapter-sec` 固定切段。
3. `videoshot?aid=&cid=&index=1` 取雪碧图 + 每格秒数,切片。第 i 格 = `index[i]` 秒,格序号 = `图序号*(img_x_len*img_y_len)+格内序号`。
4. 按章节分组,每章拼成 5×4(可配)带 mm:ss 时间戳的联系表。
5. 输出 `manifest.json` + `SUMMARY_TEMPLATE.md` + 所有联系表 jpg。

**关键实现点**:
- 文件名用秒数不用 mm:ss(冒号是 Windows 非法字符),联系表画面上仍显示 mm:ss。
- `sprite_coverage_sec` 记录雪碧图覆盖终点,未覆盖区间在底稿里标 ⚠️ 警告。

## 产物

- `manifest.json`:每章 start/end/帧数/联系表文件/covered + 3 个 source URL(video/meta/videoshot)。
- `SUMMARY_TEMPLATE.md`:按章分节的总结底稿,带联系表链接和未覆盖警告。
- `chXX_标题_起止秒_pN.jpg`:带时间戳的章节联系表。

## 章节级总结工作流(脚本之后,必须做)

脚本只完成"视频→图片",读图理解由 agent 完成:

1. 跑脚本,读 `manifest.json`,确认章节数、覆盖情况。
2. **逐章** `read_image` 该章所有联系表(p1/p2...全读)。
3. 从画面提取:章节大标题卡、角落插件/概念标签、烧录字幕、PPT 文字、软件界面演示。
4. 每章写:这章讲了什么 → 涉及的确切名称(包名/术语)→ 关键结论/操作步骤。
5. 汇总进 `SUMMARY_TEMPLATE.md`:开头附来源 URL 和未覆盖区间说明,按章组织。
6. 用 `present` 交付底稿(如用户要文件),或在回复里直接给出按章总结。

并行加速:章节多时用 `workflow` 或 `subagent`,把不同章节联系表分发给多个 agent 并行读图,再汇总——这是章节级总结相对单清单的最大效率杠杆。

## 坑

- 付费/充电视频雪碧图可能只覆盖预览段,按 `sprite_coverage_sec` 标注未覆盖(实测同一视频不同时点覆盖到 50:36 或 42:43 不等)。
- 抽帧/雪碧图可能是占位图,先抽一帧验真。
- 关键帧步长通常 5~6 秒,快速切换的标题卡可能漏;关键段可换 index 或结合评论区线索。
- 教程视频术语/包名多在画面标签而非口播字幕,视觉路径更准。
- AI 总结 -403 别反复换 header 硬试,直接降级。

## 验证

产出须按章覆盖、含确切名称(包名级)+ 时间戳 + 来源 URL;未覆盖区间明确标注。不写泛泛生态总结。

## 产出格式

每章:标题 / 时间段 / 讲了什么 / 涉及的确切名称 / 关键结论;文末附来源 URL 与覆盖局限。
