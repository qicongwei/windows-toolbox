#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
scan_all.py —— 全盘文档扫描器

遍历所有本地盘，收集文档类文件，剪枝程序目录。
输出 JSON 清单 + 统计摘要，供后续筛选入库。
"""

import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DOC_EXT = {".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".md", ".csv", ".txt"}

# 目录名黑名单：命中即不进入
SKIP_DIRS = {
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information", "recovery", "recoveries",
    "node_modules", "site-packages", "dist-info", "__pycache__", "pkgs",
    ".git", ".svn", ".hg", ".idea", ".gradle", ".m2", ".cargo", ".rustup",
    ".conda", ".venv", "venv", "env", "virtualenvs", ".cache", ".npm", ".yarn",
    "appdata", "temp", "tmp", "cache", "caches", "logs", "log",
    "extensions", "plugins", "lib", "libs", "include", "bin", "obj", "build", "dist",
    "$windows.~bt", "$windows.~ws", "windows.old", "msocache",
}

# 路径片段黑名单
SKIP_PARTS = ("\\site-packages\\", "\\node_modules\\", "\\.git\\", "\\__pycache__\\",
              "\\lib\\python", "\\anaconda3\\pkgs", "\\eeglab", "\\oraclejdk")

MAX_TXT = 300 * 1024   # txt/md 超过 300KB 视为数据文件


def should_skip_dir(name: str) -> bool:
    n = name.lower().strip()
    if n in SKIP_DIRS:
        return True
    if n.startswith(".") and n not in (".workbuddy", ".obsidian"):
        return True
    return False


def scan_root(root: Path, out: list, stats: dict):
    stack = [str(root)]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not should_skip_dir(e.name):
                                stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            p = e.path
                            ext = os.path.splitext(p)[1].lower()
                            if ext not in DOC_EXT:
                                continue
                            if any(x in p.lower() for x in SKIP_PARTS):
                                continue
                            sz = e.stat().st_size
                            if ext in (".txt", ".md") and sz > MAX_TXT:
                                stats["skipped_big_text"] += 1
                                continue
                            if sz == 0:
                                stats["skipped_empty"] += 1
                                continue
                            st = e.stat()
                            out.append({
                                "path": p, "ext": ext, "size": sz,
                                "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d"),
                            })
                            stats["files"] += 1
                            stats["bytes"] += sz
                            stats["by_ext"][ext] += 1
                    except (PermissionError, OSError):
                        stats["errors"] += 1
        except (PermissionError, OSError):
            stats["errors"] += 1


def main():
    roots = []
    for letter in "CDEFGQ":
        d = Path(f"{letter}:\\")
        if d.exists():
            roots.append(d)

    out_dir = Path(__file__).parent
    result = []
    stats = {"files": 0, "bytes": 0, "errors": 0,
             "skipped_big_text": 0, "skipped_empty": 0,
             "by_ext": Counter(), "by_drive": Counter()}

    t0 = time.time()
    for r in roots:
        before = len(result)
        scan_root(r, result, stats)
        n = len(result) - before
        stats["by_drive"][r.drive] = n
        print(f"  {r.drive} 完成：{n} 个文档  ({time.time()-t0:.0f}s)")

    (out_dir / "_scan" / "all_docs.json").parent.mkdir(exist_ok=True)
    with open(out_dir / "_scan" / "all_docs.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)

    print()
    print(f"总计 {stats['files']} 个文档，{stats['bytes']/1024/1024/1024:.1f} GB，耗时 {time.time()-t0:.0f}s")
    print("按盘：", dict(stats["by_drive"]))
    print("按类型：", dict(stats["by_ext"].most_common()))
    print(f"跳过：超大文本 {stats['skipped_big_text']} · 空文件 {stats['skipped_empty']} · 权限错误 {stats['errors']}")
    print(f"清单：{out_dir / '_scan' / 'all_docs.json'}")


if __name__ == "__main__":
    main()
