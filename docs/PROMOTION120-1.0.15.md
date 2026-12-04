# RelaxTune 0.5.6 / ProMotion120 1.0.15-1

日期：2026-12-04。基线为 RelaxTune 0.5.5 / `9f78e18827b64d0507688c7f4ae20d594ca9fad4`，本轮仅升级内嵌高刷供体，不合并到 main，也不自动创建 tag / Release。

## 精确输入与归属

| 输入 | 大小（bytes） | SHA-256 |
| --- | ---: | --- |
| 用户提供的 ProMotion 120Hz 1.0.15-1 RootHide DEB | 22,680 | `aeae08028cc92ff437cfd40079bd006e88a47e24b617831215ca2da086f8dfed` |
| 原样 ProMotion120.dylib | 106,608 | `6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07` |

新会话恢复输入时必须核对这两个精确指纹；不同文件名或下载来源不能代替字节校验。供体由 doimty 提供，保留原始 Mach-O / 代码签名字节，不冒称获得其源码或为本项目原创。主项目许可见 LICENSE；第三方二进制不因本项目许可而重新授权。

## 集成边界

- 供体复制到 `layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib`，仅改安装文件名，不改二进制内容。
- `src/Refresh.x` 仍只在进程启动时、`Enabled && HighRefresh` 均开启后，以 `RTLD_NOW | RTLD_LOCAL` 从同目录手动加载。相同目录保留其 `@loader_path/.jbroot/` 依赖路径。
- 供体 helper Filter 仍为普通目标不匹配的 bundle `com.12233sjjs.relaxtune.manual-loader-only`，避免自动注入绕过启动开关。这不是针对外部手动加载器的安全边界。
- 主 Filter 保留 UIKit、SpringBoard、UserNotificationsUIServer、SpringBoardOutofCallUI 的并集，不新增或删去目标。各功能原有进程守卫和开关继续有效。
- 主动画、文件夹例外、唤醒/解锁、0.5.5 spring/时长配对优化、默认关闭的桌面淡化、网络/TCP、僵尸清理、手动内核脚本均不改。
- 总开关和高刷默认仍为开启，保存偏好不迁移、不重置；唤醒/解锁、TCP、僵尸清理与桌面淡化默认仍关闭。
- 供体对高刷、持续 keepalive 和自动游戏节奏的行为按原始二进制保留。不能只凭包描述认定其具体游戏识别范围或性能收益已验证。

## 源码重建与历史归档

使用 RootHide Theos 固定提交 `958fea4f779943505b15b93c88bb4db8d97b346d`，执行：

```sh
python3 tests/test_preferences.py
python3 tests/test_promotion_adapter.py
make package FINALPACKAGE=1 THEOS_PACKAGE_SCHEME=roothide -j2
dpkg-deb -x packages/*.deb work/extracted
python3 tests/test_preferences.py work/extracted
python3 tests/test_promotion_adapter.py work/extracted
```

完整 CI 还必须执行 sanitizers、网络/内核、macOS 实际 Logos 动画/桌面淡化夹具、旧源定点失败对照及包检查。源代码或语法检查不能代替这些实际执行。

`dist/`、`tools/promotion120/patch_refresh.py` 与 [旧集成说明](PROMOTION120-INTEGRATION.md) 保留为 **0.5.1 / 1.0.14-1 历史二进制补丁档案**。不要用旧脚本给新输入打补丁，不要把历史 DEB 当作 0.5.6，也不要把旧 52 页签名、1024 组 loader 模拟结果宣传为新供体测试。0.5.6 是新的 Theos 源码重建，其最终 DEB 指纹和执行结果以对应 Actions 与独立交付记录为准。

## 安装与验收限制

仅适用于 iOS 16.x / Relaxin / RootHide `iphoneos-arm64e`；不是标准 rootless 包。首次安装/升级后重载 SpringBoard、完全关闭并重开目标 App。更改总开关或高刷开关后也必须这样操作；不支持热卸载活动 Substrate hooks。

不要同时安装冲突列表中的其他高刷插件。先保存上一版 DEB 作为回退；异常时通过包管理器禁用/卸载。本轮未连接越狱 iPhone、未安装或运行、未验证真实 PAC/AMFI/注入策略、未测面板 Hz、游戏 FPS、帧时间、耗电、温控或长期稳定性。静态 CodeDirectory 页摘要一致不等同系统信任链验证，也不保证一直 120Hz 或游戏 120FPS。新供体可能增加耗电与发热。
