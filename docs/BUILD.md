# 从源码本地构建（只读游戏输入）

仓库不含游戏、图集、字体和二进制安装器；构建并不意味着你可以再分发字体渲染结果或游戏EXE。使用前阅读NOTICE。

## 1. 环境

- Windows x64；Python 3.12+（部分图集生成源码使用3.12语法）；安装 `requirements.txt`。
- 合法持有支持的v1.12游戏，原EXE哈希见README。游戏目录必须位于仓库之外，不能把整个游戏复制进仓库。
- 自行准备许可合适的CJK字体，明确确认嵌入/图像输出的使用条件。仓库没有默认SimHei路径，不会下载字体。

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 -m unittest discover -s tests -v
```

上述命令不启动游戏。不要为了运行构建工具关闭安全软件。

## 2. 离线候选

```powershell
py -3.12 tools/build_candidate.py --game-dir "<合法游戏目录>" --font "<中文字体文件绝对路径>" --output candidate_local
py -3.12 tools/test_candidate_static.py --game-dir "<合法游戏目录>" --candidate candidate_local
```

输出在 `build/candidate_local/`。构建会读取原EXE和17条房间文本源偏移，写新EXE/图集/元数据/报告，**不安装、不启动游戏、不写原游戏目录**。已有输出目录会拒绝覆盖。

选择不同字体可能改变字宽、行数和排版，甚至触发高度限制而停止。不要把原SimHei版本的EXE哈希当成任意字体的预期结果。新构建必须单独验收。

## 3. 制作本地补丁目录

```powershell
py -3.12 tools/package_candidate.py --game-dir "<合法游戏目录>" --candidate candidate_local --output local_package --version 0.3
```

输出 `dist/local_package/`，包含最小源码变化片段、助手、用户本地生成图集及安装器源码，不含完整游戏EXE。然后可以使用Python入口：

```powershell
py -3.12 dist/local_package/patch_manager.py install --game-dir "<完整测试副本>"
py -3.12 dist/local_package/patch_manager.py verify --game-dir "<完整测试副本>"
py -3.12 dist/local_package/patch_manager.py uninstall --game-dir "<完整测试副本>"
```

安装/卸载不会运行游戏，版本/文件/回执不匹配时拒绝覆盖或删除。原版与汉化EXE在同一目录仍共享存档/配置。

## 4. 自包含GUI EXE（可选）

本地0.3.1原构建使用 Python3.12.6 x64、zlib1.3.1、PyInstaller6.22.3、Community Hooks2026.10、Tcl/Tk8.6。`installer/build_oneclick.ps1`按此锁定；不自动安装依赖。

先将**实际构建环境**中的运行时许可原文复制到 `dist/local_package/Licenses/`，包括Python LICENSE、PyInstaller COPYING（含bootloader exception）、hooks LICENSE、Tcl/Tk license.terms。不要拿不匹配版本的许可替代。然后：

```powershell
powershell -NoProfile -File dist/local_package/build_oneclick.ps1
```

输出 `Momodora3ZH_Setup.exe`。它为Windows x64单文件，内含Python/Tk及补丁资源，目标电脑无需Python。已有构建输出会停止，避免覆盖旧产物。

构建后再次在完整隔离游戏副本测试安装、校验、卸载、同名冲突和文件修改拒绝；图形界面应能正常显示。不要直接发布未经验收的EXE。SmartScreen可能提示未知发布者，不能因此要求用户关闭系统保护。

## 5. 公开提交限制

`build/`、`dist/`、EXE/DLL/PNG/ZIP/字体/原游戏格式默认忽略。**不要用 `git add -f` 强行上传**。当前发布范围仅源码/译表/文档；公开安装器Release需要先解决字体输出授权并重新验收。

只提交自己有权分发的改动；不上传原游戏EXE、完整解包GML、GMK、关卡BIN、存档或账号凭据。
