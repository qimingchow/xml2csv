# XML → CSV 自动转换 + 局域网总表汇总

机台输出的 `.XML` 自动转换为 `WEI MIN` 格式的 `.CSV`，并把该片晶圆的汇总统计
追加到局域网主机上的总表。纯 Python 标准库，无第三方依赖。

> 转换规律已用真实样本逐字节核对：单片 CSV 与总表汇总行均与原文件**完全一致**。

---

## 一、把项目传到 GitHub（Mac 终端操作）

> 前提：Mac 已装 `git`（终端输入 `git --version` 能显示版本即可）。
> 下面 `<你的用户名>` / `<仓库名>` 换成你自己的。

### 1. 在本地把项目变成 git 仓库
```bash
cd ~/Downloads/repo          # 进入解压后的 repo 目录(按实际路径改)
git init                     # 初始化
git add .                    # 添加全部文件
git commit -m "初始版本：XML转CSV + 总表汇总工具"
git branch -M main           # 主分支命名为 main
```

### 2. 在 GitHub 上建一个空仓库
- 方式 A（网页）：登录 github.com → 右上角 **+** → **New repository** →
  填仓库名 → **不要**勾选 Add README → **Create repository**。
- 方式 B（命令行，需先装 GitHub CLI：`brew install gh` 并 `gh auth login`）：
  ```bash
  gh repo create <仓库名> --public --source=. --remote=origin --push
  ```
  用了方式 B 可直接跳到第 4 步。

### 3. 关联远程仓库并推送
```bash
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```
> 推送时若要求登录，用户名填 GitHub 用户名，密码处需填 **Personal Access Token**
> （github.com → Settings → Developer settings → Personal access tokens 生成）。

### 4. 出包：两种方式任选

**方式 A — 手动触发（先试这个）**
1. 打开仓库网页 → 顶部 **Actions** 标签 → 左侧选 **build-windows-exe**。
2. 右侧 **Run workflow**（可填 Python 版本，默认 3.12）→ 点绿色 Run。
3. 跑完(约 1~2 分钟)点进这次运行，底部 **Artifacts** 下载 `xml2csv-windows`。

**方式 B — 打 tag 自动发布 Release**
```bash
git tag v1.0
git push origin v1.0
```
构建完成后，仓库 **Releases** 页会出现 `v1.0` 发布，附带
`xml2csv-windows.zip`（exe + 配置 + 说明 + 示例，全部打包在一起）。

### 5. 以后改了代码再次发布
```bash
git add .
git commit -m "说明你改了什么"
git push
git tag v1.1            # 想发新版就打新 tag
git push origin v1.1
```

> 也可在任意一台有 Python 的 Windows 上双击 `build.bat` 本地打包，效果相同。

---

## 二、机台电脑上使用

1. 把发布包里的 `xml2csv.exe`（带图标）放到某目录，双击运行。
2. 首次运行会在 exe 同目录**自动生成** `config.ini` 和 `header_template.csv`
   （发布包里也已附带，可直接编辑）。
3. 用记事本编辑 `config.ini`：
   - `watch_dir`：机台输出 XML 的目录（如 `D:\file`）
   - `output_dir`：CSV 输出目录，留空＝同监控目录
   - `[master] file`：局域网总表路径，支持
     `\\192.168.1.10\share\FullBinReport-2026-5-S020.CSV` 或映射盘 `Z:\...`
   - `enabled`：是否往总表写数据（true/false）
4. 编辑 `header_template.csv` 可改 CSV 头部任何固定字段
   （ScanNum、TesterNumber、CommPort、MaximumBin 等）。
   `{FILENAME}`、`{TESTTIME}` 两个占位符请保留，程序会自动替换。
5. 改完重新运行 exe。需要开机自启，把 exe 快捷方式放进 `shell:startup` 即可。

`sample/` 里附了一个示例 XML，可放进 `watch_dir` 试转换。
命令行加 `--once` 表示只转换现有文件一次后退出（测试用）。

---

## 三、转换规律

**单片数据区**：XML 内每条 `序号=f0,f1,…,f19` 映射为 CSV 一行（55 列）：
`TEST`=行序号，`BIN/POLAR`=f4，`VF1`=f7，`VF3`=f6，`IR`=f9，`LOP1`=f11，
`WLP1`=f13，`WLD1`=f12，`HW1`=f8，`PosX`=f0，`PosY`=f1，其余列留空。
数值原样照搬，不重新格式化。

**头部**：`FileName`=`<BinBarcode>.csv`，`TestTime` 由 `<OutputTime>` 格式化；
`ScanNum`、`TesterNumber` 等 XML 中不存在的字段是测试机固定配置，
来自 `header_template.csv`，可自行修改。

**总表汇总行**：前 7 列取自 XML（Barcode/Machine/Bin/OP/Lot/Day/Qty），
其后每个测项（VF1…WLP1）输出该片所有 die 的 min/avg/max/std，
四舍五入 2 位小数并去尾零；未测项输出 `0,0,0,0`。

---

## 四、设计说明

- **轮询而非文件事件**：机台低配、总表在网络共享上，轮询无依赖、exe 更小、
  对 UNC/映射盘更可靠，1–2 秒延迟无影响。间隔可在 `config.ini` 调整。
- **总表并发安全**：多机台可写同一总表，用 `.lock` 互斥；总表被 Excel 占用
  或网络抖动会自动重试；总表不存在可自动建表写表头。
- **防重复**：总表末行已是该条码则跳过追加。
- **标准差**：默认总体(population)，可在 `config.ini` 改为 sample。

## 五、文件清单

| 文件 | 说明 |
|---|---|
| `xml2csv.py` | 主程序（纯标准库） |
| `.github/workflows/build.yml` | GitHub Actions 打包工作流（带 Python 版本选择） |
| `app.ico` | exe 图标 |
| `build.bat` | 本地一键打包（可选） |
| `config.ini` | 配置示例 |
| `header_template.csv` | CSV 头部模板 |
| `sample/` | 示例 XML |
| `使用说明.md` | 中文使用说明 |
