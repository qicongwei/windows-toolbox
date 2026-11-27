# Windows 小工具集

三个日常用得上、都遵循同一条设计原则的小工具：**默认只读，加开关才动手。**

磁盘清理和批量改名这类操作，出错的代价是不可逆的。所以这三个脚本默认全都是「先给你看会发生什么」，确认无误之后再显式加参数执行。

## 1. `batch_rename.py` — 批量重命名

把一个文件夹里的文件按 `前缀_序号.扩展名` 统一改名。按大小排序，保证多次运行结果一致（这点很重要，按修改时间排序会因操作系统行为产生漂移）。

```bash
python batch_rename.py "D:/某文件夹"                    # 只预览，不改任何文件
python batch_rename.py "D:/某文件夹" --prefix 报告       # 指定前缀
python batch_rename.py "D:/某文件夹" --prefix 报告 --apply   # 真正执行
```

| 参数 | 说明 |
|---|---|
| `--prefix` / `-p` | 前缀，默认为文件夹名 |
| `--start` / `-s` | 起始序号，默认 1 |
| `--width` / `-w` | 补零位数，默认 3（001、002…） |
| `--sort` | 依据 `size` / `name` / `mtime` / `ctime`，默认 `size` |
| `--ext` | 只处理指定扩展名，如 `pdf,jpg` |
| `--all` | 连 `.` 开头的隐藏文件也处理 |
| `--apply` | 真正改名（不加则只预览） |

只处理本层，不进子文件夹。双击运行会进入交互模式。

## 2. `scan_all.py` — 全盘文档扫描

遍历所有本地盘收集文档类文件（pdf / docx / pptx / xlsx / md / csv / txt），剪枝程序目录（`node_modules`、`site-packages`、`AppData`、各类缓存共 30 多条黑名单），输出 JSON 清单加统计摘要。

```bash
python scan_all.py              # 扫描并输出清单
```

用途是给「我的资料到底散在哪些角落」这类问题一个客观答案。输出可直接喂给后续的去重、归档或入库脚本。

## 3. `clean_dev_cache.ps1` — 开发缓存清理

安装或卸载大型 Python / AI 项目之后，磁盘上会留下三类残留：

| 类别 | 默认行为 | `-Deep` 行为 |
|---|---|---|
| `caches/temp` 下的 `pip-unpack-*` 等临时解包目录 | 清理 | 清理 |
| pip 的 HTTP 缓存 | 保留 | 清空 |
| conda 的 `pkgs` 缓存 | 保留 | `conda clean --all` |

```powershell
.\clean_dev_cache.ps1              # 安全模式，只清纯垃圾
.\clean_dev_cache.ps1 -Deep        # 深度清理
.\clean_dev_cache.ps1 -DryRun      # 只看会清什么
.\clean_dev_cache.ps1 -RuntimeRoot "E:/dev"     # 指定运行时根目录
```

默认只清临时目录——那部分清掉没有任何副作用，重装时 pip 会自己重建。pip 缓存和 conda pkgs 则是「删了下次装包要重新下载」的等价交换，所以放在 `-Deep` 后面要你显式确认。

运行时根目录的解析顺序：参数 `-RuntimeRoot` → 环境变量 `DEV_RUNTIME_ROOT` → 默认 `D:/40_Runtime`。conda 位置会自动探测 `anaconda3` 或 `miniconda3`，可用空间按该目录所在盘统计，不写死盘符。

`clean_dev_cache.bat` 是给不想敲 PowerShell 的场景准备的包装：双击走安全模式，`clean_dev_cache.bat deep` 走深度清理。

## 环境

- Python 3.8+（`batch_rename.py`、`scan_all.py`，只用标准库）
- Windows PowerShell 5.1+（`clean_dev_cache.ps1`）

`clean_dev_cache.ps1` 保存为 **UTF-8 with BOM**。PowerShell 5.1 读无 BOM 的 UTF-8 文件会按 ANSI 解码，中文注释里的引号会错位导致语法报错——如果你要改这个文件，注意别让编辑器把 BOM 去掉。

## 许可

MIT。
