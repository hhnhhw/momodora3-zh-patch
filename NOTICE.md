# 权利、来源与公开边界

## 非官方项目

这是Momodora III的非官方简体中文本地化预览源码项目，与游戏权利人无隶属关系。原游戏、美术、角色、音乐、英文原文等权利归各自权利人。请合法持有游戏。

代码许可不扩大到原游戏内容。`translations/`含为精确查表使用的英文对照与译文草稿，不包含完整游戏脚本；英文对照与原作衍生部分的使用仍受原权利约束。请勿以本仓库代码许可为依据分发原游戏或整合版。

## 格式参考

GM8.0资源结构与解密研究参考：

- OpenGMK/OpenGMK，固定提交 `9e4282e6d19f4dd00961811840ddc3e11da6dd5a`，GPL-2.0-only。
- https://github.com/OpenGMK/OpenGMK/tree/9e4282e6d19f4dd00961811840ddc3e11da6dd5a/gm8exe
- 涉及 `gamedata/gm80.rs`、资源读取、script/object/CodeAction布局。OpenGMK不提供本项目这一完整EXE回包器；本项目Python写回是对应加密变换的实现。

早期房间格式研究参考GMare Alpha03：

- https://github.com/xfixium/GMare/tree/f7fad6382ac6b78f6313ae8fcca19548eb649548
- 当前公开构建不改写关卡BIN，只读核验文本位置。

原版本识别依据之一：
https://github.com/Ladnok/Momo-3-Autosplitter

项目新增Python/GML生成器/安装器代码以GPL-2.0-only提供，许可证正文见LICENSE；保留现有第三方声明。用户自己的游戏不会因此被重新许可。

## 字体与二进制暂不发布

本地验证图集使用本机 SimHei 渲染。**发布包中不含字体文件**，只含该字体输出的位图。字体本身及其位图输出的再分发适用范围由使用者自行确认；若你的使用场景受限，请按 `docs/BUILD.md` 指定自己有权的字体重新构建并重新验收。图集为二值白字黑键位图，非字体嵌入。

## 自包含安装器运行时

本地构建的单EXE包含Python、Tcl/Tk、zlib和PyInstaller bootloader。二进制重分发时需携带实际构建版本的许可原文，包括PyInstaller bootloader exception和Community Hooks条款。不要把游戏内容或字体授权误认为已被这些运行时许可覆盖。

## 不公开的材料

原游戏EXE/DLL、完整游戏复制目录、存档、配置个人路径、GMK/完整提取GML、原字体、原图片与声音、调试截图、凭据与令牌均排除。仓库中的验证摘要已经去除原始机器路径；其结果仅对应说明中的本地版本，不保证不同构建、字体或硬件同样通过。
