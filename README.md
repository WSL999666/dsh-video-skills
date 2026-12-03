# DSH 技能备份 — 换电脑恢复说明

本备份包含两个自建技能 + 一个自动化脚本，用于 B 站视频（字幕/AI总结被登录墙挡时）通过关键帧雪碧图逐帧读图做总结。

## 包内结构

```
DSH-skills-backup/
├── README-安装说明.md              ← 本文件
├── video_chapter_summary.py        ← 脚本副本（根目录，方便单独取用）
├── video-content-extraction/
│   └── SKILL.md                    ← 基础方法技能
└── video-chapter-summary/
    ├── SKILL.md                    ← 章节级总结增强技能
    └── video_chapter_summary.py    ← 脚本副本（随技能一起）
```

## 一、恢复技能（SKILL.md）

### 找到新电脑的技能目录
DSH 技能默认目录：`~/.agents/skills/`，对应 Windows 路径通常是：
```
C:\Users\<你的用户名>\.agents\skills\
```
（本备份来自 `C:\Users\A\.agents\skills\`。新电脑把 `<你的用户名>` 换成实际用户名，通常是 `C:\Users\<用户名>\`。）

### 复制方法（任选其一）

**方法 A：手动复制**
1. 把本备份里的 `video-content-extraction` 和 `video-chapter-summary` 两个文件夹整个复制到新电脑的 `C:\Users\<用户名>\.agents\skills\` 下。
2. 重启 DSH（或新开会话），技能即出现在可用技能列表。

**方法 B：用 skill_manage 导入**
在 DSH 里对每个技能执行（内容为对应 SKILL.md 全文）：
```
skill_manage(action="create", name="video-content-extraction", description="...", body="<SKILL.md 全文>")
```
> 注意：若同名技能已存在会走 patch，需要先 read。

## 二、脚本运行依赖

脚本 `video_chapter_summary.py` 仅需：
- Python 3（任意 3.8+）
- Pillow：`pip install pillow`

无需 requests（脚本用标准库 urllib 发请求）。

## 三、脚本用法

```bash
python video_chapter_summary.py "BV1REx46NEc4" -o ./chapters_out
# 或传 URL，可调参数
python video_chapter_summary.py "https://www.bilibili.com/video/BV1REx46NEc4" \
    --cols 5 --rows 4 --max-per-chapter 40 --chapter-sec 300
```

产物：
- `manifest.json`：章节信息与来源 URL
- `SUMMARY_TEMPLATE.md`：总结底稿
- `chXX_*.jpg`：各章节联系表（带 mm:ss 时间戳）

脚本自动完成"视频→按章图片"，之后由 agent（或你自己）逐章 `read_image` 联系表、读画面上的标题/标签/字幕写出总结。

## 四、核心原理速记

B 站字幕需登录、AI 总结接口 -403、mp4 抽帧是加密占位图。真正可用的是公开关键帧雪碧图接口：
```
GET https://api.bilibili.com/x/player/videoshot?aid={aid}&cid={cid}&index=1
```
返回 `image[]`（雪碧图）+ `index[]`（每格秒数）。第 i 格画面 = `index[i]` 秒。切成单帧拼成联系表后直接读图。

## 五、已知坑

- 付费视频雪碧图可能只覆盖预览段，注意 `sprite_coverage_sec` 标注。
- Windows 文件名不能含冒号，脚本里时间戳用秒数命名，画面上仍显示 mm:ss。
- 抽帧可能遇占位图，先验一帧再批量。
