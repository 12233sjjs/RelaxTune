# MemTrim 0.1.2 / RelaxTune 0.5.13 集成

## 范围与入口

入口为 **设置 → cc优化系统 → MemTrim 内存优化**。内存优化、深度优化、SpringBoard 清理和 SquidGesture 截图泄漏修复均由原版 MemTrim 实现，不是 RelaxTune 仿写的算法。每个功能的按钮/开关/偏好行为保留原面板。MemTrim 与 cc 功能开关独立，关闭 cc 总开关不会停用 MemTrim；高刷和中文 FakeClockUp 的既有开关也不因本次集成改变。

供体：`com.crctdd.memtrim` 0.1.2，`iphoneos-arm64e`，176808 bytes，SHA256 `a1cce038aaebd34dbc511046c87a4fc02e682de63edcda665adedb50b7bff8fc`。作者 crctdd，https://crctdd.github.io/repo/ 。跨会话恢复时从作者仓库重新下载并确认与用户原附件 SHA256 完全一致，不使用“同名但不同内容”的包。

16 个原始 payload 中，仅不安装 `Library/PreferenceLoader/Preferences/MemTrim.plist`；其余 15 个文件逐字节、模式原样保留：

- `MemTrimClient`、`MemTrimSquidFix`、`MemTrimToast`、`MemTrimURL` 四个 dylib 及各自 Filter；
- `MemTrimPrefs.bundle` 原中文设置、Info.plist、资源；
- `usr/libexec/memtrimd` 和 `Library/LaunchDaemons/com.crctdd.memtrim.daemon.plist`。

原始 postinst/prerm 以原字节和 0755 模式归档于 `third_party/memtrim/original-files/`，活动 prerm 原样保留。所有权边界：固定的 0.5.12 基线包及 MemTrim 供体 data/control tar 条目均为数值 UID/GID **501/20**，名称写作 root/wheel。最终重建对 **完整 DEB 的 data.tar 与 control.tar 所有条目**（含目录 `.`、全部旧载荷、供体、helper、control 与维护脚本）统一规范为数值 root **0/0**、root/wheel。规范器只改 owner 字段；普通文件 bytes、模式、类型、路径/链接、mtime 与其余非 owner 元数据逐项核验，不能称原数值 owner 得到保留。13 项规范器测试和最终 DEB 实际 owner 门禁用于验证。本包的数字 root 归属避免把注入程序交给 mobile 写入。原供体没有 LICENSE，不声称本项目许可证授予第三方二进制新的许可。

活动 postinst 有一处明确安全偏离：不再以 root 对 `/var/mobile/Library/MemTrim` 执行 mkdir/chown/chmod，而调用新增 `RelaxTuneMemTrimPrepare`。辅助程序先用 RootHide 解析固定路径，读取 mobile 身份，将 supplementary groups 设为单 mobile 组、setgid、setuid，并以两阶段 getgroups 接受空组或唯一 mobile 组，拒绝其他组；检查 real/effective UID/GID，要求恢复 root 必须以 EPERM 失败，再完整复验身份和组；**之后**才以 mobile 创建目录、拒绝最终符号链接、以 FD 检查 owner/group 并 fchmod 0700。没有 root 修复回退；已有 root-owned/异常目录会失败，不跟随链接修改目标。helper 在 bootout 旧服务前执行，失败不继续停止/启动服务。此为新增可审源码，不修改任何 MemTrim Mach-O。

## 服务与安装

原安装流程会探测 `user/foreground`，否则使用 `system`。当前先由降权 helper 安全准备 mobile 运行目录，再 bootout 旧服务，由 `memtrimd --configure` 配置，然后 bootstrap/检查注册/kickstart。原 prerm 在 remove/upgrade/deconfigure 时卸载服务。没有额外 reset/迁移用户偏好或强制 respring。

本包与独立 `com.crctdd.memtrim` 冲突，**禁止强制共装或覆盖所有权**。已有独立版应先通过包管理器正常卸载，再安装本包。安装后重载 SpringBoard，并完全退出重开设置。只面向原 iOS16 Relaxin / RootHide 环境，不支持标准 rootless。

原主开关和条件性的 SquidGesture 修复首次默认 ON，mobile 服务常驻；未发现定时或阈值自动 normal/deep 调度。normal/deep 由手动或 URL 请求触发，会实际分配并触碰内存，可能导致系统 Jetsam、后台 App 重载或短时卡顿。**不要与手动内核模块已应用的实验性 24 小时内存压力延迟参数混用**；首轮验证保持僵尸清理关闭。请先保存工作，再尝试内存/深度清理。不能承诺释放量、后台应用不重载、更高 FPS 或更低功耗。SpringBoard 清理会发送其进程内内存警告、清理部分 URL 缓存/请求堆回收，并非全系统无风险缓存清空。SquidGesture 修复针对原版检测到的插件/选择器，不代表无该插件也需要安装它。

## 保留与验证

以 0.5.12 commit `02c13f9f3b192a9b8618d1b765f83f654ac76874` 为边界：全部 `src/`、原 `prefs/RootController.m`、既有 layout 文件保持原字节。Makefile 只追加设置 category 和独立安装 helper 的编译，不改变旧目标的源文件/链接设置；Root.plist 只追加 MemTrim group/button，不修改旧设置项、键或默认值。新的 category 用 jbroot 定位目录，显式 loadAndReturnError，检查真实供体的 MTPreferencesController/PSViewController（不是 PSListController），并保留 specifier/parent/root 上下文后原生 push；实际 Mach-O chained bind 的 `_OBJC_CLASS_$_PSViewController` 已独立核验，原生夹具按同一继承关系构造，并用旧 PSListController 限制作为必拒的回归变异控制；失败可显示 NSError 与路径。

可复核命令：

```sh
python3 tests/test_preferences.py
python3 tests/test_fakeclockup_integration.py
python3 tests/test_fakeclockup_guards.py
python3 tools/fakeclockup/check_localization.py
python3 tools/fakeclockup/test_negative_controls.py
python3 tests/test_memtrim_integration.py
python3 tests/test_memtrim_guards.py
python3 tests/test_memtrim_lifecycle.py
python3 tests/test_memtrim_bridge.py --validate-only
# macOS / Apple Foundation：实际处理器原生 mock + 旧源/变异控制
python3 tests/test_preferences_bridge.py
python3 tests/test_memtrim_bridge.py
# 成品布局检查 (DEBIAN 必须一并提取)
dpkg-deb -x package.deb work/extracted
dpkg-deb -e package.deb work/extracted/DEBIAN
python3 tests/test_memtrim_integration.py work/extracted
```

`--validate-only` 不编译/执行原生 Objective-C，不能称原生通过。隔离 lifecycle 测试只执行临时前缀的脚本副本，launchctl/daemon 为无害 mock，不在开发设备安装或启停服务。二进制代码页摘要自洽不等于 PAC/AMFI/RootHide 信任链验收。

实际成功记录只以最终 Actions 与交付验证文件为准。尚未在用户设备执行真实 Settings 导航、后台服务加载、内存释放量、App 保活、共存或温控功耗验收。
