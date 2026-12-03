#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_chapter_summary.py — B站视频「按章节自动抽帧 + 联系表 + manifest」生成器

用途：给一个 BV 号或视频 URL，自动完成：
  1. 取视频元数据（aid/cid/duration/title）
  2. 取官方章节 view_points（无章节则按固定时长切）
  3. 走 videoshot 雪碧图接口（无需登录），切片成逐帧图片
  4. 按章节分组，每章拼成带时间戳的联系表
  5. 输出 manifest.json + SUMMARY_TEMPLATE.md，并标注付费/截断导致的未覆盖区间

之后的「读图理解 + 写总结」由 agent 逐章 read_image 联系表完成（视觉信息模型读，脚本不硬 OCR）。

依赖：仅标准库 + Pillow
用法：
  python video_chapter_summary.py BV1REx46NEc4 -o ./chapters_out
  python video_chapter_summary.py "https://www.bilibili.com/video/BV1REx46NEc4" --cols 5 --rows 4
"""

import argparse
import json
import os
import re
import sys
import urllib.request

HEADERS = {
    "Referer": "https://www.bilibili.com/",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Cookie": ("buvid3=9A1D2B3C-4E5F-7890-ABCD-123456789012infoc; "
               "buvid4=ABCDEF12-3456-7890-ABCD-123456789012infoc"),
}


def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_bytes(url):
    if url.startswith("//"):
        url = "https:" + url
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def parse_bvid(value):
    m = re.search(r"(BV[0-9A-Za-z]{10})", value)
    return m.group(1) if m else value.strip()


def fmt_ts(sec):
    sec = int(sec)
    return "%02d:%02d" % (sec // 60, sec % 60)


def sanitize(name):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", name)[:40]


def fetch_meta(bvid):
    d = get_json("https://api.bilibili.com/x/web-interface/view?bvid=" + bvid)
    if d.get("code") != 0:
        raise RuntimeError("view 接口失败: %s %s" % (d.get("code"), d.get("message")))
    data = d["data"]
    page = (data.get("pages") or [{}])[0]
    return {
        "bvid": data["bvid"],
        "aid": data["aid"],
        "cid": page.get("cid", data["cid"]),
        "title": data["title"],
        "duration": page.get("duration", data["duration"]),
    }


def fetch_chapters(meta, fallback_sec):
    """章节来自 player/v2 的 view_points；没有则按固定时长切。"""
    d = get_json("https://api.bilibili.com/x/player/v2?bvid=%s&cid=%s"
                 % (meta["bvid"], meta["cid"]))
    pts = (d.get("data") or {}).get("view_points") or []
    chapters = [
        {"title": p.get("content") or "章节%d" % (i + 1),
         "start": int(p.get("from", 0)), "end": int(p.get("to", 0))}
        for i, p in enumerate(pts)
    ]
    if chapters:
        return chapters, "view_points"
    chapters = []
    for start in range(0, meta["duration"], fallback_sec):
        chapters.append({
            "title": "分段 %s" % fmt_ts(start),
            "start": start,
            "end": min(start + fallback_sec, meta["duration"]),
        })
    return chapters, "fallback:%ds" % fallback_sec


def fetch_frames(meta, outdir):
    """sprite 接口返回 image[] + index[]，第 i 格对应 index[i] 秒。"""
    url = ("https://api.bilibili.com/x/player/videoshot?aid=%s&cid=%s&index=1"
           % (meta["aid"], meta["cid"]))
    d = get_json(url)
    if d.get("code") != 0:
        raise RuntimeError("videoshot 接口失败: %s" % d.get("message"))
    data = d["data"]
    imgs = data["image"]
    idx = data["index"]
    nx, ny = int(data["img_x_len"]), int(data["img_y_len"])
    sx, sy = int(data["img_x_size"]), int(data["img_y_size"])
    per_sheet = nx * ny

    from PIL import Image
    frames = []
    for n, u in enumerate(imgs):
        raw = get_bytes(u)
        path = os.path.join(outdir, "_sprite_%02d.jpg" % (n + 1))
        with open(path, "wb") as f:
            f.write(raw)
        im = Image.open(path).convert("RGB")
        for j in range(per_sheet):
            flat = n * per_sheet + j
            if flat >= len(idx):
                break
            x, y = (j % nx) * sx, (j // nx) * sy
            if x + sx > im.width or y + sy > im.height:
                continue
            frames.append((int(idx[flat]), im.crop((x, y, x + sx, y + sy))))
    # sprite 原图留档可选：默认删掉省空间
    for n in range(len(imgs)):
        p = os.path.join(outdir, "_sprite_%02d.jpg" % (n + 1))
        if os.path.exists(p):
            os.remove(p)
    return frames


def build_sheets(frames, cols, rows, prefix, outdir, max_frames):
    from PIL import Image, ImageDraw
    tw, th = frames[0][1].size if frames else (480, 270)
    selected = frames[:max_frames]
    if not selected:
        return []
    per = cols * rows
    sheets = []
    for b in range(0, len(selected), per):
        chunk = selected[b:b + per]
        sheet = Image.new("RGB", (cols * tw, rows * (th + 20)), "white")
        draw = ImageDraw.Draw(sheet)
        for k, (t, img) in enumerate(chunk):
            x, y = (k % cols) * tw, (k // cols) * (th + 20)
            sheet.paste(img.resize((tw, th)), (x, y))
            draw.text((x + 4, y + th + 2), "%s (%ds)" % (fmt_ts(t), t), fill="black")
        name = "%s_p%d.jpg" % (prefix, b // per + 1)
        sheet.save(os.path.join(outdir, name), quality=88)
        sheets.append(name)
    return sheets


def main():
    ap = argparse.ArgumentParser(description="B站视频按章节抽帧生成联系表")
    ap.add_argument("video", help="BV号或视频URL")
    ap.add_argument("-o", "--outdir", default="./chapters_out")
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--chapter-sec", type=int, default=300,
                    help="无官方章节时的默认分段秒数")
    ap.add_argument("--max-per-chapter", type=int, default=40,
                    help="每章最多取多少帧（防联系表过多）")
    args = ap.parse_args()

    from PIL import Image  # noqa: F401  提前失败提示
    bvid = parse_bvid(args.video)
    outdir = os.path.abspath(args.outdir)
    os.makedirs(outdir, exist_ok=True)

    print("[1/4] 读取元数据 ...")
    meta = fetch_meta(bvid)
    print("     %s | %s | %ds" % (meta["bvid"], meta["title"], meta["duration"]))

    print("[2/4] 读取章节 ...")
    chapters, chapter_src = fetch_chapters(meta, args.chapter_sec)
    print("     %d 章, 来源=%s" % (len(chapters), chapter_src))

    print("[3/4] 拉取关键帧雪碧图并切片 ...")
    frames = fetch_frames(meta, outdir)
    if not frames:
        raise RuntimeError("没有拿到任何帧")
    coverage = max(t for t, _ in frames)
    print("     帧数=%d, 覆盖到 %s / %s" % (len(frames), fmt_ts(coverage), fmt_ts(meta["duration"])))

    print("[4/4] 按章节切片、拼联系表 ...")
    manifest_chapters = []
    lines = ["# %s — 章节级总结工作底稿" % meta["title"], "",
             "- BV: %s" % meta["bvid"],
             "- 时长: %s" % fmt_ts(meta["duration"]),
             "- 雪碧图覆盖到: %s" % fmt_ts(coverage),
             "- 章节来源: %s" % chapter_src, ""]
    if coverage < meta["duration"] - 5:
        lines += ["> ⚠️ 关键帧只覆盖到 %s，%s–%s 区间无画面证据，总结时需标注未覆盖。"
                  % (fmt_ts(coverage), fmt_ts(coverage), fmt_ts(meta["duration"])), ""]

    for i, ch in enumerate(chapters, 1):
        s, e = ch["start"], ch["end"]
        picked = [(t, im) for t, im in frames if s <= t <= e]
        # 文件名不能含冒号，时间戳在此处用秒数；联系表画面上仍显示 mm:ss
        prefix = "ch%02d_%s_%ds-%ds" % (i, sanitize(ch["title"]), s, e)
        sheets = build_sheets(picked, args.cols, args.rows, prefix, outdir,
                              args.max_per_chapter)
        covered = coverage >= s
        manifest_chapters.append({
            "no": i, "title": ch["title"], "start": s, "end": e,
            "frames": len(picked), "sheets": sheets, "covered": covered,
        })
        lines += ["## %d. %s (%s–%s)" % (i, ch["title"], fmt_ts(s), fmt_ts(e)),
                  "- 帧数: %d" % len(picked), "- 覆盖: %s" % ("是" if covered else "否")]
        for sh in sheets:
            lines.append("- 联系表: [%s](%s)" % (sh, sh))
        lines.append("- 本章总结: （agent 读图后填写）")
        lines.append("")

    manifest = {
        "bvid": meta["bvid"], "title": meta["title"],
        "duration": meta["duration"], "sprite_coverage_sec": coverage,
        "chapter_source": chapter_src,
        "source_urls": {
            "video": "https://www.bilibili.com/video/" + meta["bvid"],
            "meta": "https://api.bilibili.com/x/web-interface/view?bvid=" + meta["bvid"],
            "videoshot": "https://api.bilibili.com/x/player/videoshot?aid=%s&cid=%s&index=1"
                         % (meta["aid"], meta["cid"]),
        },
        "chapters": manifest_chapters,
    }
    with open(os.path.join(outdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open(os.path.join(outdir, "SUMMARY_TEMPLATE.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("\n完成。产物目录: %s" % outdir)
    print("  - manifest.json")
    print("  - SUMMARY_TEMPLATE.md")
    print("  - %d 张章节联系表" % sum(len(c["sheets"]) for c in manifest_chapters))
    print("下一步：逐章 read_image 联系表，把画面文字填进 SUMMARY_TEMPLATE.md。")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
