# RelaxTune 0.5.9：用原版 FakeClockUp 替换动画加速

## 变更性质

这不是 0.5.8 的“参考 FakeClockUp”实现。根据用户要求，本版将用户上传的 FakeClockUp 1.0.0 的 **9 个 Library 文件逐字节打入同一个 DEB**，包括原始动画 dylib、Filter、原版设置程序、图标、PreferenceLoader 入口及许可证。文件路径、内容和可执行权限保持，不重命名/补丁/重签第三方二进制。

- 输入 DEB SHA-256：`87068cbebbdfc44a10fee7a9f02f9cfbce95f363c162bdd0715a3b9c8ad15e14`，45,694 字节。
- 动画 dylib SHA-256：`d98db5e9d9f25160b9dea9cb555804d2d0bc89660072eac203139aac3130029f`。
- 原版设置程序 SHA-256：`1b5851edd3c934ef92da8def3470b513f7ee055c59e2811b4f132305d8ae18eb`。
- 原作者：novi、ichitaso；原包 ID：`com.ichitaso.fakeclockup`。
- 上游：<https://github.com/ichitaso/FakeClockUp>；原包内 Apache-2.0 许可证原样保留。
- 完整来源、文件指纹和未改动的非动画文件见 `third_party/fakeclockup/manifest.json`。包内另放置 `Library/ccSystem/FakeClockUp/{manifest.json,LICENSE,NOTICE}`。

## 避免叠加旧动画引擎

`Makefile` 不再编译 `src/Animation.x`；`Tweak.x` 不再调用 `RTInstallAnimationHooks`。因此 RelaxTune 自己的 UIView、PropertyAnimator、SBF、受限 CALayer 计时 Hook 不进入新版主 dylib。旧源码、数学 helper 与夹具仅为历史参考保留；它们的旧版测试不能证明新供体的 iOS 运行行为，本版 CI 不把旧动画 Hook 夹具计为新引擎测试。

供体使用原始 `FakeClockUp.plist`（UIKit Bundle Filter），独立注入并读自己的偏好。保持原版行为，包括其与 RelaxTune 不同的覆盖范围及名单/动画语义，不声称保留旧版文件夹、减弱动态效果、重复动画、唤醒/解锁等防护策略。

## 设置与升级

1. 安装 0.5.9 后，重载 SpringBoard，完全退出并重开目标 App。
2. 在“设置 → FakeClockUp”配置原版动画开关、速度和 App 名单。cc优化系统页面也提供同一原版控制器的入口；嵌套入口的设备导航仍需实机确认，独立入口保留作为原生使用路径。
3. cc优化系统的开关改名为“功能开关（不含动画）”：继续控制高刷、网络、桌面淡化及僵尸进程清理，**不控制独立 FakeClockUp 动画模块**。关闭动画请使用 FakeClockUp 自身开关。
4. 旧 RelaxTune 的 `AnimationAcceleration` 等 0–10 等级及单独唤醒/解锁开关不再工作，不自动换算到 FakeClockUp。旧保存值不被重置，回退到旧版时仍可读取。原先装过 FakeClockUp 的用户保留其已有偏好；升级不覆盖它们。
5. 桌面淡化实验仍沿用旧 `AnimationExcludedApps` 值，界面改名为“桌面淡化屏蔽名单”；它不控制 FakeClockUp 的动画。FakeClockUp 使用自己的 App 名单。
6. ProMotion120 仍为原始 1.0.15-1；更改 cc 功能开关或高刷开关须重载 SpringBoard 并重开 App。

### 原版倍率与默认名单（注意与旧版方向不同）

FakeClockUp 的 `duration` 是**时长系数，越小越快**：`1.0` 为原速、`0.5` 约2倍、默认 `0.4` 约2.5倍、`0.3` 约3.33倍；不是旧版“数值越大越快”的0–10等级。建议先用原版默认0.4或较温和的0.5，再按设备观感调整。

无已有偏好时，供体默认开启、时长系数0.4、**白名单模式**：SpringBoard/WidgetRenderer默认参与，普通App须在原版名单中逐个启用；如希望按全局排除方式使用，可在原版界面切换黑名单模式。本整合不擅自改变名单模式或预填App，不把未加速的白名单外App说成集成失效。

普通调速/名单设置会发送原版 Darwin 通知，已注入进程可更新之后的调用；正在播放或已经缓存的动画不一定逆向恢复。**首次替换引擎、安装、变更注入策略和高刷开关仍须重载SpringBoard/重开相关App。**

上述契约已从上传二进制四个slice及固定上游引擎提交 `1b4985b0598f4bc1a5276e8bcd39a7fbe150b872` 交叉核对；可读源码快照为 `753f09310664a55b018b44459f3ee56beacacd81`。官方包索引列出的SHA-256也与上传包一致，但这不等于取得源码到DEB的可复现构建证明。

## 冲突与安装边界

- 仅适用于 **iOS 16.x / Relaxin / RootHide**；不是标准 rootless 包，不把 arm64 二进制简单改标为 arm64e。
- FakeClockUp、旧 novi FakeClockUp 与本整合包不能同时安装。`control` 增加 `com.ichitaso.fakeclockup`、`jp.novi.fakeclockup`、`jp.novi.fakeclockup2` 冲突。若包管理器提示先卸载独立版本，应先确认其拟卸载项；不要用强制覆盖选项绕过冲突。不会运行卸载/安装命令或自动改用户设备。
- 使用原供体文件，仍依赖 RootHide 的真实 dyld 路径、注入策略和信任链。被注入器禁止加载的 App 不会因本整合自动绕过限制。
- 保留 0.5.8 的高刷供体、主 Filter、网络代码、桌面淡化代码、Settings 读写、僵尸清理和手动内核脚本；音效仍未打包，内核脚本不自动运行。
- 历史 `dist/` 为旧 0.5.1 归档，**不是 0.5.9 成品**。本版从对应新分支 Actions 下载；不合并 main、不创建 tag/Release。

## 能验证与不能验证的内容

源码/成品检查可证明：供体字节与指纹、文件布局、Mach-O 架构与依赖、代码签名页摘要的一致性、旧动画编译入口移除、相关默认值、非动画模块未改，以及实际 CI 构建通过。原非动画单元测试/原生夹具继续执行。

这些检查 **不是** 实际 iPhone PAC/AMFI 信任验证，也不能执行预编译 iOS 供体的完整 UIKit 生命周期。未进行目标设备安装、偏好页面导航、与高刷 Hook 同时运行、动画取回/复制/重添、帧时间/游戏 FPS、功耗温控或长期稳定性验收。不保证消除卡顿或使全部场景流畅；若出现异常，应停用 FakeClockUp 并重载 SpringBoard、重开 App 对照，或退回已知版本。
