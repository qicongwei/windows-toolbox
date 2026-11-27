#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
batch_rename.py  —  批量重命名单个文件夹内的文件

规则：前缀_序号 + 原扩展名        例：报告_001.pdf
排序：文件大小由小到大（同大小按文件名，保证结果可复现）
编号：从 1 开始，补零到 3 位（001、002 ... 100）
范围：只处理该文件夹本层，不进子文件夹
默认：只预览，不改任何文件；加 --apply 才真正改名

用法一（交互，双击或在终端里直接跑）：
    python batch_rename.py

用法二（带参数）：
    python batch_rename.py "D:\\某个文件夹"
    python batch_rename.py "D:\\某个文件夹" --prefix 报告
    python batch_rename.py "D:\\某个文件夹" --prefix 报告 --apply

可选参数：
    --prefix/-p   前缀，默认取文件夹名
    --start/-s    起始序号，默认 1
    --width/-w    补零位数，默认 3
    --sort        排序依据 size|name|mtime|ctime，默认 size（由小到大）
    --ext         只处理指定扩展名，逗号分隔，如 pdf,jpg
    --all         连隐藏文件（. 开头）也处理
    --apply       真正执行改名（不加则只预览）
"""

import argparse
import os
import sys
import unicodedata
from pathlib import Path

SORT_NAMES = {
    "size": "文件大小由小到大",
    "name": "文件名 A→Z",
    "mtime": "修改时间由早到晚",
    "ctime": "创建时间由早到晚",
}


def human_size(n):
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    v = float(n)
    while v >= 1024 and i < len(units) - 1:
        v /= 1024.0
        i += 1
    return "%d%s" % (n, "B") if i == 0 else "%.1f%s" % (v, units[i])


INVALID_CHARS = '\\/:*?"<>|'


def check_prefix(prefix):
    """前缀合法性检查，返回错误说明或 None"""
    if not prefix:
        return "前缀不能为空"
    bad = [c for c in prefix if c in INVALID_CHARS]
    if bad:
        return '前缀里不能有 %s 这些字符（Windows 文件名不允许）' % " ".join(bad)
    if prefix != prefix.strip():
        return "前缀首尾不要带空格"
    if disp_w(prefix) > 120:
        return "前缀太长，文件名可能超出 255 字符上限"
    return None


def make_sort_key(mode):
    if mode == "name":
        return lambda p: p.name.lower()
    if mode == "mtime":
        return lambda p: (p.stat().st_mtime, p.name.lower())
    if mode == "ctime":
        return lambda p: (p.stat().st_ctime, p.name.lower())
    # 默认 size：大小相同用文件名做次级排序，避免顺序抖动
    return lambda p: (p.stat().st_size, p.name.lower())


def collect(folder, ext_filter, include_hidden, sort_mode):
    files = [p for p in folder.iterdir() if p.is_file()]
    if not include_hidden:
        files = [p for p in files if not p.name.startswith(".")]
    if ext_filter:
        allowed = {e.strip().lower().lstrip(".") for e in ext_filter if e.strip()}
        files = [p for p in files if p.suffix.lower().lstrip(".") in allowed]
    files.sort(key=make_sort_key(sort_mode))
    return files


def build_plan(files, prefix, start, width):
    plan = []
    for idx, p in enumerate(files, start=start):
        new_name = "%s_%0*d%s" % (prefix, width, idx, p.suffix)
        plan.append((p, new_name))
    return plan


def short(s, limit=42):
    return s if len(s) <= limit else s[: limit - 3] + "..."


def char_w(ch):
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def disp_w(s):
    return sum(char_w(c) for c in s)


def ellipsis(s, limit):
    """按显示宽度截断，中文算 2 列"""
    if disp_w(s) <= limit:
        return s
    out, w = "", 0
    for ch in s:
        cw = char_w(ch)
        if w + cw > limit - 3:
            break
        out += ch
        w += cw
    return out + "..."


def pad(s, width):
    return s + " " * max(0, width - disp_w(s))


def print_plan(folder, plan, prefix, start, width, sort_mode):
    changed, unchanged, conflict = [], [], []
    for old, new in plan:
        if new == old.name:
            unchanged.append((old, new))
        elif old.with_name(new).exists():
            conflict.append((old, new))
        else:
            changed.append((old, new))

    print("")
    print("目录 : %s" % folder)
    print("规则 : %s_序号   排序: %s   编号: %d 起，%d 位补零" %
          (prefix, SORT_NAMES.get(sort_mode, sort_mode), start, width))
    print("统计 : 共 %d 个文件   待改名 %d   已是目标名 %d   目标重名 %d" %
          (len(plan), len(changed), len(unchanged), len(conflict)))
    print("-" * 78)
    for old, new in plan:
        if new == old.name:
            mark = "不变"
        elif old.with_name(new).exists():
            mark = "重名"
        else:
            mark = "改名"
        print("  [%s]  %s ->  %s %10s" %
              (mark, pad(ellipsis(old.name, 42), 42),
               pad(ellipsis(new, 42), 42), human_size(old.stat().st_size)))
    print("-" * 78)

    if conflict:
        print("注意：以下目标文件名已被占用，执行时会跳过，不会覆盖：")
        for old, new in conflict:
            print("   %s  ->  %s" % (old.name, new))
    if unchanged:
        print("提示：%d 个文件已是目标格式，将保持原样。" % len(unchanged))
    return changed, unchanged, conflict


def apply_plan(changed):
    done = 0
    failed = []
    for old, new in changed:
        target = old.with_name(new)
        if target.exists():
            failed.append((old.name, new, "目标已存在"))
            continue
        try:
            old.rename(target)
            done += 1
        except OSError as e:
            failed.append((old.name, new, str(e)))
    print("")
    print("已重命名 %d 个文件。" % done)
    if failed:
        print("失败 %d 个：" % len(failed))
        for o, n, why in failed:
            print("   %s -> %s   (%s)" % (o, n, why))
    return done, failed


def resolve_folder(raw):
    raw = (raw or "").strip().strip('"').strip("'")
    p = Path(raw).expanduser() if raw else Path.cwd()
    if not p.is_absolute():
        p = (Path.cwd() / p)
    return p


def pause(msg="按回车退出..."):
    try:
        input(msg)
    except EOFError:
        pass


def interactive():
    print("=" * 60)
    print(" 批量重命名（只处理一个文件夹的文件，不进子文件夹）")
    print("=" * 60)
    raw = input("文件夹路径（直接回车 = 当前目录）: ")
    folder = resolve_folder(raw)
    if not folder.is_dir():
        print("目录不存在：%s" % folder)
        pause()
        return 1

    default_prefix = folder.name or "file"
    prefix = input("文件名前缀（直接回车 = %s）: " % default_prefix).strip() or default_prefix
    err = check_prefix(prefix)
    if err:
        print("前缀有问题：%s" % err)
        pause()
        return 1

    files = collect(folder, [], False, "size")
    if not files:
        print("该文件夹里没有可处理的文件。")
        pause()
        return 0

    plan = build_plan(files, prefix, 1, 3)
    changed, _, _ = print_plan(folder, plan, prefix, 1, 3, "size")

    if not changed:
        print("没有需要改名的文件。")
        pause()
        return 0

    print("")
    ans = input("确认按上面的对照表改名吗？输入 y 执行，其他任意键取消: ").strip().lower()
    if ans != "y":
        print("已取消，未修改任何文件。")
        pause()
        return 0
    apply_plan(changed)
    pause()
    return 0


def main():
    if len(sys.argv) == 1:
        return interactive()

    ap = argparse.ArgumentParser(description="批量重命名单个文件夹内的文件（默认只预览）")
    ap.add_argument("folder", nargs="?", default=".", help="目标文件夹，默认当前目录")
    ap.add_argument("-p", "--prefix", default=None, help="文件名前缀，默认取文件夹名")
    ap.add_argument("-s", "--start", type=int, default=1, help="起始序号，默认 1")
    ap.add_argument("-w", "--width", type=int, default=3, help="补零位数，默认 3")
    ap.add_argument("--sort", default="size", choices=list(SORT_NAMES.keys()),
                    help="排序依据，默认 size（由小到大）")
    ap.add_argument("--ext", default=None, help="只处理指定扩展名，逗号分隔，如 pdf,jpg")
    ap.add_argument("--all", action="store_true", help="连隐藏文件一起处理")
    ap.add_argument("--apply", action="store_true", help="真正执行改名，不加则只预览")
    args = ap.parse_args()

    folder = resolve_folder(args.folder)
    if not folder.is_dir():
        print("目录不存在：%s" % folder)
        return 1

    prefix = args.prefix if args.prefix else (folder.name or "file")
    err = check_prefix(prefix)
    if err:
        print("前缀有问题：%s" % err)
        return 1
    ext_filter = args.ext.split(",") if args.ext else []

    files = collect(folder, ext_filter, args.all, args.sort)
    if not files:
        print("该文件夹里没有可处理的文件：%s" % folder)
        return 0

    plan = build_plan(files, prefix, args.start, args.width)
    changed, _, _ = print_plan(folder, plan, prefix, args.start, args.width, args.sort)

    if not args.apply:
        print("")
        print("[预览模式] 未修改任何文件。确认无误后重新运行，末尾加 --apply：")
        print('  python "%s" "%s" --prefix "%s" --apply' %
              (os.path.abspath(__file__), folder, prefix))
        return 0

    if not changed:
        print("没有需要改名的文件。")
        return 0

    apply_plan(changed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
