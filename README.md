# DSH 视频总结技能 — 安装说明

两个技能：字幕/AI 总结被登录墙挡住时，用 B 站公开的关键帧雪碧图（videoshot）逐帧读图，提取插件清单或做章节级总结。

提供两种安装方式：**方式 A 一键安装（推荐）** 和 **方式 B 手动放技能文件**。

---

## 方式 A：一键安装标准插件（推荐）

仓库里的 `bundle/` 是一个标准 DSH 插件包，装一次即自动注册两个技能，无需手动复制 SKILL.md。

### 从插件市场 / 命令安装
1. 先下载本仓库：`git clone https://github.com/WSL999666/dsh-video-skills.git`
2. 在 DSH 里安装本地插件目录，指向解压后的 `bundle` 文件夹：
   - 界面方式：DSH → **插件（Plugins）** → **添加插件 / Add plugin** → 选本地目录 → 指向 `dsh-video-skills/bundle`
   - 命令方式：`dsh plugin --profile <你的profile> add /路径/dsh-video-skills/bundle`
3. 启用后重启 DSH。
4. 验证：给 DSH 一个 B 站视频链接说"按章节总结"，技能会被自动加载。

安装后插件页会显示「B站视频章节总结技能」，含中英文标题、说明、图标和详情。

### bundle 内容
```
bundle/
├── package.json              ← 插件清单（dsh.bundle.patch）
├── cordis.patch.yml          ← 注册插件行
├── index.js                  ← 通过 ctx.skills.register() 注册两个运行时技能
├── locale/{zh,en}.json       ← 插件标题/说明
├── docs/DETAIL.md            ← 插件详情页
├── icon.svg                  ← 图标
└── video_chapter_summary.py  ← 随附的一键总结脚本
```

---

## 方式 B：手动放技能文件（不使用插件）

如果不想装插件，直接把技能文件放到技能目录：

1. 把 `video-content-extraction/` 和 `video-chapter-summary/` 两个文件夹复制到：
   - Windows：`C:\Users\<用户名>\.agents\skills\`
   - macOS/Linux：`~/.agents/skills/`
2. 重启 DSH，技能即出现在可用技能列表。
3. 脚本 `video_chapter_summary.py` 可单独使用。

---

## 脚本用法（两种方式都要）

脚本 `video_chapter_summary.py` 仅需 Python 3.8+ 和 Pillow（`pip install pillow`），用标准库发请求，无需 requests。

```bash
python video_chapter_summary.py "BV1REx46NEc4" -o ./chapters_out
python video_chapter_summary.py "https://www.bilibili.com/video/BV1REx46NEc4" \
    --cols 5 --rows 4 --max-per-chapter 40 --chapter-sec 300
```

产物：`manifest.json`（章节信息）、`SUMMARY_TEMPLATE.md`（总结底稿）、`chXX_*.jpg`（带时间戳的章节联系表）。脚本完成"视频→按章图片"，之后由 AI 逐章读图写总结。

---

## 核心原理

B 站字幕需登录、AI 总结接口 403、mp4 抽帧是加密占位图。真正可用的是公开关键帧雪碧图接口：
```
GET https://api.bilibili.com/x/player/videoshot?aid={aid}&cid={cid}&index=1
```
返回 `image[]`（雪碧图）+ `index[]`（每格秒数）。第 i 格画面 = `index[i]` 秒。切成单帧拼成联系表后直接读图——教程视频画面上烧录的标题卡、插件标签、字幕比口播字幕更准。

## 已知限制

- 付费/充电视频雪碧图可能只覆盖预览段，注意 `sprite_coverage_sec` 标注。
- Windows 文件名不能含冒号，脚本用秒数命名，画面仍显示 mm:ss。
- 抽帧可能遇占位图，先抽一帧验真再批量。
- 关键帧步长通常 5~6 秒，快速切换的标题卡可能漏。
