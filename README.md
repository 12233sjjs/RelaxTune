# cc优化系统

为 iPhone 13 Pro / iOS 16.6.1 / Relaxin 制作的实验性插件。当前版本 **0.5.16 TEST**，仅提供 **RootHide / iphoneos-arm64e** 构建；以 0.5.15 为基线，保留平衡省电、滚动时序兼容、原中文面板和 ProMotion120 供体，不含 MemTrim，不适用于标准 rootless。

## 0.5.16 TEST：减少 FCU 动画热路径的无效工作

- 只修改 FCU 两处关联记录访问：没有旧时长记录时不重复写入空记录；非循环动画不查询用不到的循环恢复记录。真实旧记录仍按原规则清理，循环恢复和线程局部 finally 保护保留。
- 0.5.15 的电源/温度准入、原倍率、滚动豁免、所有设置与默认值保持不变。高刷加载器、原 ProMotion120 及其保活保持原字节，不因低电量模式而新增禁载规则。
- 使用同一真实 Logos hook 与计数夹具对照固定 0.5.15，记录关联读写操作；这不是 CPU 时间、功耗或续航的实测，不承诺明显省电或固定百分比。
- 没有新增轮询、后台任务、内存清理、私有供体控制或温控修改。详见 [热路径减负与验证边界](docs/FCU-LOW-OVERHEAD.md)。本版仍为 TEST，安装后重载 SpringBoard 并完全退出重开 App。

## 0.5.15 TEST：平衡省电，但保留强制高刷（沿用）

- 新增 **平衡省电（保留高刷）**，默认开启。高刷加载器、供体及其保活不变；仍由原功能开关/120Hz开关控制，改变高刷仍须重载桌面并重开App。此模式不主动关闭高刷，也不关闭系统低电量模式或温控；实际120Hz不作保证。
- 开启时，FCU 应用进程保持原速，不修改保存的 FCU 开关、倍率和白/黑名单。桌面/小组件渲染进程仍按 FCU 开关加速；系统低电量模式或严重/临界温度时暂停新的调速，状态恢复后自动恢复。关闭本模式恢复原 FCU 选择策略。
- 通过官方电源/温度通知缓存状态，不新增定时轮询，不在动画 setter 中查询系统状态；仅桌面/小组件进程订阅这两个通知。
- 本模式暂停原来可选的五秒僵尸回收定时器，保留原开关值；关闭本模式时恢复原逻辑。该定时器原本默认关闭，因此默认配置下不能宣称减少了原有五秒唤醒。
- **省电效果未测量**。强制高刷及供体常驻回调保留，本次只减少有限的可选开销；不能承诺续航提升、温度降低或收益百分比。无后台清理、MemTrim、系统省电/温控伪装或供体热卸载。
- 安装升级后重载 SpringBoard 并完全退出重开 App。完整设计、A/B步骤、局限见 [平衡省电说明](docs/BALANCED-POWER.md)。CI/macOS mock 不等于真机功耗或 dyld/PAC/AMFI 验收。

## 0.5.14 TEST：滚动停止回摆兼容候选（历史；本版保留）

- 唯一动画设置入口仍为 **设置 → cc优化系统 → FakeClockUp 动画设置**；保存的开关、时长系数、白/黑名单和默认值不迁移、不重置。
- 从固定上游 `753f09310664a55b018b44459f3ee56beacacd81` 重建 FakeClockUp，只对已知 `bounds` / `bounds.origin` / `.x` / `.y` 属性动画保留原生时长与弹簧参数。不是原供体引擎逐字不变，也不是已确认微信内部根因。
- 不关闭 `UIScrollView.bounces`、惯性、下拉刷新，不改滚动代理或手势；其他动画继续沿用 FCU。普通视图的 bounds 大小动画也会被保守豁免，晚设 keyPath 与动画组外层时长不在覆盖内。
- 重复动画恢复增加 finally 安全与原状态恢复；新原生 duration 清除过期循环记录。高刷、网络、桌面淡化、手动内核功能及中文面板保留。
- 本版没有 MemTrim、安装 helper、maintainer 脚本或新 daemon。只推新测试分支，不改 main、不发 Release、不自动安装。
- 详见 [机制、局限和真机验收步骤](docs/SCROLL-STOP-COMPATIBILITY.md)。静态签名页和 macOS 实际源 mock/负控不等于 iOS UIKit、微信、dyld/PAC/AMFI 或流畅度验收。
- 安装后重载 SpringBoard、完全退出并重开微信，再做相同列表中部停滚对照。**在真机确认前只能称为测试候选，不能保证已经去掉回摆。**

以下版本说明为历史；其中“原始引擎”“原供体字节不变”等只描述对应历史版本，不描述 0.5.14 的活动引擎。

## 0.5.12：只保留 cc优化系统内的中文动画设置入口

- 移除 `Library/PreferenceLoader/Preferences/FakeClockUp.plist`，不再在设置插件列表中单独显示 FakeClockUp；唯一入口为 **设置 → cc优化系统 → FakeClockUp 动画设置**。
- 完整沿用 0.5.11 中文面板二进制（SHA256 `635b5568d068f08b905ff1ed3399df746acbabbc7a3d446ee8d7d6f5c53d3a37`），包括 47 项界面文案和速度显示标题；不改动画指令、设置键、参数、白/黑名单逻辑或现有偏好。
- 沿用 0.5.10 显式 RootHide 设置加载桥接，不依赖已移除的顶层入口。除中文面板外仍打包的七份原始供体文件（含引擎）、120Hz、网络、桌面淡化和内核模块不变；不再声称九个供体文件全部原样。
- 删除内页关于“系统设置中另有原版入口”的过时说明。仅删除入口文件，不卸载内置面板/引擎，不重置设置，不新增安装脚本。
- 中文补丁、固定原始二进制、映射和独立字节验证器已随源码上传，可运行 `python3 tools/fakeclockup/check_localization.py` 和 `python3 tools/fakeclockup/test_negative_controls.py` 复核。Apache-2.0 许可与原作者署名保留。
- 覆盖升级后重载 SpringBoard，并从多任务完全退出后重开“设置”。不要再单独安装 FakeClockUp。本次 CI/静态检查不等于实机 UIKit、PAC/AMFI、帧率或功耗验收；实际交付与测试结果以本分支 Actions 和交付记录为准。
- 详见 [本次单入口与中文界面说明](docs/FAKECLOCKUP-SINGLE-ENTRY.md)。以下 0.5.10、0.5.9 的九文件/独立入口说明为历史，不描述当前包。


## 0.5.10：修复内置 FakeClockUp 设置入口

- 将“cc优化系统 → FakeClockUp 动画设置”改为显式加载：运行时用 `jbroot()` 定位原版 bundle，检查加载结果和主控制器类型后，通过 Preferences 原生导航打开；不再把顶层 PreferenceLoader entry 当成嵌套链接直接解析。
- 若设备端仍有安装路径、依赖或信任问题，显示具体失败原因、实际路径及可用的 NSError 信息，不再只有 `(null)`。
- 仅修改 RelaxTune 设置入口；原版 FakeClockUp 九个文件、ProMotion120 1.0.15-1、其余功能和已保存偏好不变。无需另装独立 FakeClockUp，仍禁止同时安装。
- 补充实际入口处理器的原生夹具与旧源/变异负对照；夹具不等于真实 iOS 设置导航、PAC/AMFI 或设备效果验收。安装后重载 SpringBoard，并彻底退出后重开“设置”。

## 0.5.9 历史：引入原始 FakeClockUp

- **直接使用用户上传 FakeClockUp 1.0.0 的原始动画 dylib 和原版设置**，9 个 Library 文件逐字节保留，不是模仿算法。Apache-2.0 许可证、原作者署名和指纹见 [供体来源](third_party/fakeclockup/manifest.json)。
- 不再编译、调用 RelaxTune 0.5.8 的旧动画 Hook，避免两套加速叠加。高刷 ProMotion120 1.0.15-1、网络、桌面淡化、僵尸清理和手动内核模块保持原实现/默认值，音效仍不打包。
- **动画设置在“设置 → FakeClockUp”**，cc优化系统内也提供原版设置入口。动画使用 FakeClockUp 自己的开关/速度/App 名单；cc 的“功能开关（不含动画）”不控制它。旧 0–10 等级、唤醒/解锁独立设置不再生效、不自动迁移；旧保存值不重置。
- 安装后须重载 SpringBoard 并重开 App。不能与独立 FakeClockUp 同时安装，control 已声明冲突；不要强制覆盖。改变高刷/cc 功能开关后同样需要重载并重开。
- **没有目标设备验证**。静态指纹、签名页摘要、非动画夹具和 CI 构建不能证明实际 PAC/AMFI 信任、设置导航、两供体共存、帧率/耗电或卡顿已解决。
- 新包从本分支 Actions 或实际交付链接获取；历史 `dist/` / Releases 不是本版。详见 [0.5.9 替换与安装说明](docs/FAKECLOCKUP-REPLACEMENT.md)。

---

## 历史说明（0.5.8 及更早，动画部分不适用于 0.5.9）

以下保留旧设计与审计背景；涉及旧动画等级、总开关、文件夹/锁屏策略、旧动画测试的内容均仅描述对应历史版本。当前行为以上方 0.5.9 说明为准。

## 0.5.8：受限 Core Animation 动画优化

- 参考用户提供的 FakeClockUp 1.0.0 对 Core Animation 时长与重复动画的处理方式，在 RelaxTune 增加直接 `CALayer -addAnimation:forKey:` 路径：仅处理单次、常见的 `CABasicAnimation`、`CAKeyframeAnimation` 和 `CATransition`，且原时长为 0.12–1.0 秒。
- 使用副本调整时长，不修改调用方对象；重复动画、弹簧、动画组、SpringBoard、UIView / PropertyAnimator 已有计时作用域均走原生路径，避免循环节奏改变和常规动画双重加速。
- 沿用总开关、动画单项开关、进程屏蔽名单、减弱动态效果检查及已有倍率；不改设置项、默认值、已保存偏好、高刷供体或其他模块。
- 源码方法、包分析、夹具范围和验证边界见 [Core Animation 参考与实现边界](docs/ANIMATION-CORE-REFERENCE.md)。这是代码覆盖扩展，不是实机卡顿诊断或流畅度保证；设备表现仍待安装验证。

## 0.5.7：动画完成后的阶段衔接一致性

- 修正同步 completion 里继续下一段动画时，下一段可能误继承前段计时深度或 spring 转发旁路，导致同一等级出现快慢不一致的问题。普通 UIView、public spring 和 running PropertyAnimator 统一隔离完成阶段。
- 完成回调真正执行时才保存/临时清空计时作用域，回调结束或抛异常后恢复；不增加等待、异步调度、插帧或修改 completion 参数。不改变 animations block 内的正常嵌套继承。
- 倍率公式、0.12–1.0 秒范围、曲线、弹簧参数、文件夹与唤醒/解锁策略均保留。**不改已有偏好，不重置你保存的 1.5 等级或其他有效数值，高刷仍是原样 1.0.15-1。**
- 详见 [动画衔接优化说明](docs/ANIMATION-HANDOFF.md)。原生夹具、旧源负对照和最终 RootHide 构建是否通过，以对应 Actions / 交付记录为准。此项是限定范围的代码优化，**不代表已确认或消除设备上全部卡顿**。

## 0.5.6：高刷模块更新至 ProMotion120 1.0.15-1

- 将内嵌高刷模块从 1.0.14-1 原样更新为用户提供的 1.0.15-1，不修改供体代码或签名；保留 0.5.5 转场优化及其他功能。
- `Enabled` / `HighRefresh` 默认值、已有偏好和注入范围不变；仍只在进程启动时两个开关均开启才加载。**更改任一开关后须重载 SpringBoard，并重开目标 App。**
- 新版供体指纹、来源及源码重建方式见 [1.0.15 更新说明](docs/PROMOTION120-1.0.15.md)。历史 `dist/` 仍是 0.5.1 归档，并非本次成品，旧审计不可当作新包验收。
- 实际构建和测试结果以对应 Actions / 交付记录为准；未做越狱真机安装、面板 Hz/FPS、游戏节奏、功耗或温控实测。

## 0.5.5：桌面 / App 转场计时与热路径优化

- 嵌套 public spring 明确覆盖继承时长时，在自身 Hook 中完成时长与 delay 缩放，不再依赖 UIKit 原实现转发到另一被 Hook 的入口。保留普通嵌套继承语义，并在内部转发时防止二次缩放。
- 同一次 UIKit / running PropertyAnimator 调用使用局部 timing pair，一次解析启用状态、Reduce Motion 与倍率，一次计算速度；不跨动画缓存状态。SpringBoard 导出也向工厂传入本次已读取的倍率。
- 主动画等级 0 现在直接沿用系统原生路径和 SBF 导出对象，不额外重建设置。这是明确的零档 passthrough 语义收敛，不宣称与旧版所有源 speed 归一化和对象身份完全等价；不改用户保存值。
- 保留倍率公式、0.12–1.0 秒范围、曲线 / spring 参数、文件夹例外、唤醒 / 解锁默认值、桌面淡化实验开关及高刷 / 网络 / 手动内核模块。
- 验证包含不转发与转发两种 spring 原实现、旧版定点复现、101 档位数学、同调用配对快照与查询计数。构建和原生夹具的实际状态以对应 Actions / 交付记录为准。
- **未获得 iPhone 真机帧时间、录屏 A/B 或安装结果，不能保证解决用户设备的轻微卡顿。** 不把代码级重复查询减少宣传成已测得的掉帧改善。

## 0.5.4：减少桌面淡化（默认关闭的实验功能）

新增“减少桌面淡化（实验）”独立开关，位于“设置 → cc优化系统 → 视觉效果”。首次安装后重新载入 SpringBoard，再手动开启以测试受支持 App 图标缩放转场的桌面淡化；关闭开关恢复原策略。不修改现有速度、目标 App 名单或屏幕亮度，也不处理全部黑色遮罩。此为待实机验证的实验实现，构建/夹具执行状态请核对对应 Actions 和交付记录；详见 [实验范围与验证记录](docs/REDUCE-HOME-SCREEN-FADE.md)。

## 0.5.3：动画阶段时长一致性修复

- 外层 UIKit 动画 block 内新建的独立 `UIViewPropertyAnimator` 现在使用设置的加速倍率；旧逻辑将它与继承外层时长的普通嵌套动画一并挡在深度守卫外，造成两阶段的目标时长不一致。
- 嵌套 UIView 或 spring block 只有显式指定 `UIViewAnimationOptionOverrideInheritedDuration` 时才独立缩放时长和 delay；普通嵌套 block 继续由 UIKit 继承父级时长。running `UIViewPropertyAnimator` 工厂在回调期间恢复用户代码的独立动画缩放上下文，同时避免工厂内部指定初始化器重复缩放。
- 不改变加速等级换算、0.12–1.0 秒资格范围、文件夹原速、曲线/弹簧参数、唤醒/解锁开关、高刷模块或其它功能。
- macOS Logos Objective-C 夹具在基线对显式嵌套时长覆盖用例失败，修复后将重跑确认；另验证普通继承式嵌套不被错误二次缩放。
- 未取得 iPhone 帧时间 trace、录屏 A/B 或实机运行结果；此改动修正代码中可复现的阶段计时不一致，不代表已证明该设备卡顿只由此引起或保证实机流畅。

## 0.5.1：120Hz 更换为 ProMotion120 1.0.14-1

- 彻底停用旧 SpringBoard CADisplayLink 和动画帧率写入路径；原模块其他二进制代码保持不变。
- 原样集成用户提供的 ProMotion120 模块，保留其显示能力检测、系统刷新策略、App 请求、动态源、通知/悬浮恢复及 SpringBoard 持久 keepalive。
- 保留 `Enabled`、`HighRefresh` 键和默认值，启动时两者都开启才加载高刷模块。**更改这两个开关后须重载 SpringBoard 并重开目标 App**，不支持在已运行的进程内热卸载 hook。
- 动画加速、唤醒/解锁、网络、TCP_NODELAY、僵尸清理和手动内核脚本沿用包一；系统温控/低电量模式状态不由本适配器写入。
- 按 2026-11-26 最新要求，主注入 Filter 合并 ProMotion 的进程范围，其他现有功能也可在新增目标中生效；仍受原进程守卫、总开关、单项开关及动画屏蔽名单各自约束，不强制开启，不承诺所有功能覆盖所有新增进程。音效仍不打包，内核脚本仍须手动运行。
- ProMotion 原逻辑会改变部分刷新限制策略，且有持续 keepalive，可能增加耗电与发热；并非保持包一旧“低电量时撤销120Hz请求”策略。
- 见 [详细构建和审计说明](docs/PROMOTION120-INTEGRATION.md)。提供的 DEB 是对指定两份输入包的最小二进制适配；源码为下一次 Theos 重建提供等价加载适配器，不声称字节级可重现编译。
- 尚未在越狱真机安装/运行，也未测量面板 Hz、游戏 FPS、功耗或温控。

## 功能

### 0.4.12 保持启动动画阶段节奏

SpringBoard 私有动画仅转换原始时长在 0.12-1.0 秒内的阶段，更短或更长的阶段保留原时长和延迟。符合范围的时长与延迟使用相同加速倍率，避免把不同长度的启动阶段统一压到 0.12 秒。UIKit 和 SpringBoard 动画保留调用方曲线及 spring 参数，SpringBoard 转场沿用系统 timing function。等级 2 会明显缩短较短动画；此更改保持各阶段的相对节奏，没有设备帧时间测量，不能保证消除实机卡顿。

### 0.4.10 取消插件自身的外部黑名单排除

插件已被注入 App 后，不再读取 RootHide 的黑名单，也不再按固定游戏 Bundle ID 直接退出。
动画、等待网络恢复和 TCP 模块仍按插件各自开关工作；“动画屏蔽名单”仍是独立的手动设置。
这不改变 Relaxin/RootHide 的启动注入规则：如果黑名单让系统完全不加载插件，
仅安装此 deb 无法使 App 进程内的钩子生效，需要先允许该 App 的插件注入。

### 0.4.9 衔接计时与文件夹排除

主动画加速时，同步缩短受控转场的启动延迟，避免只缩短动画时长后留下原等待间隔。
嵌套动画不再重复覆盖曲线或追加从当前状态开始的选项，保留调用方原有阶段关系。
文件夹开合的中央、图标、内外层淡入淡出设置及专用动画入口跳过加速和曲线替换，使用系统动画。
从文件夹启动 App 的普通转场继续受主动画设置控制。独立 120 Hz 请求、唤醒及解锁开关不变。
这些更改处理代码中可确认的计时不一致，不能替代真机帧时间测量；没有 iOS 16.6.1 实机结果。
接口来源和验证边界见 [衔接与文件夹参考](references/animation-0.4.9.md)。

### 0.4.7 独立动画加速

主动画、锁屏唤醒、锁屏解锁分别设置 `0.0–10.0` 的加速等级，步长 `0.1`。
`0` 保持原速度，数值越大越快，`10` 对应最高 `10×` 播放速度；实际速度系数为 `1 + 0.9 × 等级`。
取消原先额外的 `0.8` 时长系数，UIKit 和 SpringBoard 共用同一方向的换算。
主动画保留调用方曲线与 spring 参数；主动画偏好不存在或非数值时默认等级 `3.0`（约 `3.7×`），已保存的有效数字偏好（包括 `0`）不覆盖。唤醒和解锁各有独立开关，默认关闭、等级默认 `0`。
旧版“动画时长比例”不迁移；若新等级缺失则回退到默认 `3.0`，用户可在设置中改为 `0` 或其他等级。锁屏切换不会写入这些设置。
锁屏解锁加速只调整认证后的动画、壁纸及松手后的完成转场，不缩短 Face ID 或密码校验。
私有接口会先检查运行时签名，不匹配则保持系统行为。没有 iOS 16.6.1 实机结果。
实现依据与覆盖边界见 [动画参考](references/animation-0.4.7.md)；GitHub Speedster 与其他实现的兼容性评估见 [动画加速调研](references/animation-speed-github-20261129.md)。

### 0.4.8 删除全部低电量管理和温控模块

已删除“王者荣耀前台停用低电量”“锁屏省电”“禁用口袋高温”“锁定阳光暴晒”及对应实现。
不再监听前台游戏或锁屏事件来切换低电量，不再载入电源管理私有框架，也不处理旧版低电量恢复标记。
旧偏好值不再读取，升级保持当前低电量状态；需要改变时请在控制中心手动选择。
系统自身温控和低电量模式仍由 iOS 管理。三个动画加速等级及独立 120 Hz 设置保持不变。

### 0.4.2 TCP 小包低延迟

新增独立开关，默认关闭，受总开关控制。启用后，在已注入 App 通过 `socket()` 新建 IPv4/IPv6 TCP socket 时设置 `TCP_NODELAY`，减少 Nagle 算法对小数据发送的等待；App 后续仍可覆盖此设置。参考 [libuv 的 TCP 实现](https://github.com/libuv/libuv/blob/v1.51.0/src/unix/tcp.c) 的标准 socket 选项用法，不依赖 SuperNetwork 二进制。

只覆盖命中该函数 hook 的连接，不影响 UDP/QUIC、系统网络服务或绕过该入口的网络框架。不提高信号强度、不解除套餐限速、不保证游戏延迟或下载速度改善，也不强制修改所有流量优先级。小包数量增加可能提高耗电。更改开关后完全退出并重开目标 App，以便新连接应用设置；存量连接不被强行重置。未进行 iPhone 实机性能验证。

| 设置 | 实际行为 | 默认 |
| --- | --- | --- |
| 总开关 | 停止本插件的动画调整、网络配置及僵尸进程清理 | 开 |
| 调整动画 | 在受控时长范围内加速 UIKit 和 SpringBoard 动画，保留系统曲线与 spring 参数 | 开 |
| 动画加速等级 | 0.0–10.0，步长 0.1；0 为原速，10 最快 | 缺少有效设置时默认 3（约 3.7×）；已保存值保留 |
| 锁屏唤醒加速 | 独立加速按键/轻点/抬起唤醒动画，等级 0.0–10.0 | 关，等级 0 |
| 锁屏解锁加速 | 独立加速解锁壁纸与完成转场，等级 0.0–10.0 | 关，等级 0 |
| ProMotion 120Hz（重启生效） | 启动时按总开关和此开关加载原版 ProMotion120 1.0.15-1，覆盖其 App/系统刷新策略 | 开 |
| 等待网络恢复 | 新建的默认/临时 URLSession 配置启用 waitsForConnectivity | 开 |

UIKit 动画仅调整原始时长 0.12–1.0 秒的上述动画及其配套启动延迟，不改变长时间进度动画或所有属性动画。
桌面文件夹开合恢复系统原始速度和曲线，文件夹内启动 App 的普通转场不在排除范围。
主动画等级 0 保留原时长和系统曲线；锁屏两项等级 0 或关闭时保持其原始动画。
系统开启“减弱动态效果”时不加速动画。更改倍率后，部分 SpringBoard 设置可能需重新载入界面或重新 SpringBoard 才生效。

120 Hz 选项在启动时加载 ProMotion120 模块，包含 CADisplayLink、CAAnimation、系统刷新策略和 SpringBoard keepalive，
不只是旧版 SpringBoard CADisplayLink 请求。更改此项或总开关后，必须重载 SpringBoard 并重开 App 才能完整加载/关闭高刷模块。
该适配器不写入系统低电量模式；模块内部保留原包的刷新策略，不能再承诺旧版“低电量时恢复调用方请求”行为。
系统仍可按温度、功耗和显示策略降低实际刷新率，不能保证始终输出 120 Hz，更不保证游戏 120 FPS。
本项目不包含 CPU/GPU 锁频，不把 3240/1380 MHz 的工具读数当成可写频率档位。

网络模块不修改 TCP、DNS、基带、Wi-Fi 驱动或发射功率，不提高信号，不承诺降低延迟。
它只影响应用采用的新 URLSession 配置，不影响已有会话、直接 socket 或应用自有网络栈。
应用显式设置 waitsForConnectivity 时仍以应用设置为准。该选项只处理建连前等待，
不能恢复已经中断的连接；不会自动重发 POST、支付、上传等请求。
关闭模块后，已有会话配置仍需重启应用才恢复。
如高延迟和断流来自信号、路由器、运营商或代理，该插件无法修复根因。

插件不再因锁屏、充电、进入或退出游戏而开启/关闭低电量模式，也不执行升级恢复写入。
手动低电量模式仍由系统管理，可能影响显示刷新率。升级后可在控制中心确认所需状态。

0.1.6 的固定游戏排除和 0.1.7 的 RootHide 名单自查已在 0.4.10 取消，
当前主插件、TCP 和刷新率模块不再依据外部黑名单跳过初始化。音效模块仍不打包。
插件设置里的“动画屏蔽名单”仅关闭对应 App 进程内的动画调整，不关闭网络模块，
也不控制 SpringBoard 进程负责的 App 开合转场。
插件不会修改 Relaxin/RootHide 的设备黑名单或注入器，不提供检测伪装。
RootHide 若在启动阶段禁止注入，插件代码就无法执行；取消插件自查不能绕过这一限制。
升级或调整注入设置后需完全退出并重新打开目标 App。未进行 iPhone 实机验证。

用户提供的 `system_tweaks(1).sh` 原样保存在 `references/system_tweaks.original.sh`，
原数值已加入安装包的 `Library/ccSystem/system_tweaks.sh` 手动模块。参数审查见 `references/system-tweaks-review.md`。
模块不在安装、启动或进入游戏时自动执行，不需要固定 `/var/jb` 前缀。
在越狱终端取得 root 权限后，通过包管理器文件列表定位脚本：

```sh
script="$(dpkg-query -L com.12233sjjs.relaxtune | sed -n '\|/Library/ccSystem/system_tweaks.sh$|p' | head -n 1)"
sh "$script" apply
# 恢复本模块修改前的数值：
sh "$script" restore
```

支持原脚本六个写入值，跳过不存在、无法读取或非整数的键；写入失败时尝试恢复已经修改的值。
备份保存在 `/var/root/Library/Preferences/ccSystem/kernel-state`，重复执行不会覆盖基线。
恢复时保留其他工具后来更改的值；恢复失败则保留剩余备份。卸载插件前先执行 restore。
这些内核参数没有在目标机验证，其中 86400000 ms 是 24 小时的持续内存压力处理延迟，
不能保证改善帧率或续航，不建议将它作为常规游戏优化。重启后也不自动重放参数。

音效不是杜比，也不是所有 App 音频的全局处理。只覆盖装载该插件且采用 RemoteIO 输出回调的应用，
支持原生小端 float32 或 signed int16、单/双声道、16–192 kHz 的紧凑 PCM。
AVPlayer、AudioQueue、音频单元图连接、系统音效、DRM/卸载渲染路径不保证经过此处理。
不注入音频系统守护进程；跳过系统电话、FaceTime、相机、语音备忘录，跳过 VoiceProcessingIO，
录音和通话类别不启用滤波。AirPlay、蓝牙、不同音频路由仍需逐项实机测试。
固定预设为 100 Hz +2 dB、4000 Hz +1 dB，处理前保留约 3 dB 余量，可能比原声小。
单进程最多包装 64 次回调注册，超出后保持应用原始音频，不尝试强制处理。
默认关闭；未启用时不安装音频钩子或音频路由监听，也不初始化音频会话。
首次开启后只处理新注册的兼容回调，已在播放的 App 可能需重启才能启用。
关闭后不再包装新回调；已注册包装仍透传原始音频，重启应用可清除包装。

插件已无低电量写入或温控覆盖代码，尚无真机续航收益测量。

## 安装

本分支实验包从对应 Actions 构建产物或交付链接下载；历史 Releases 不包含本轮修改。不要同时安装两种格式。

- 本 0.5.8 分支仅交付 Relaxin / RootHide：文件名含 `iphoneos-arm64e`，按包管理器支持情况安装。
- 旧版本的标准 rootless 包不代表此集成版也支持；当前导入模块只有 arm64e RootHide 格式。
  这里的包架构名称不能用来判断手机 CPU 架构。
- 依赖 PreferenceLoader 和兼容的插件注入环境。
- 安装后重新载入 SpringBoard，在“设置 → cc优化系统”调整。
- 如 Relaxin 要求对目标 App 单独开启注入，需在其管理工具中开启后重启目标 App。

没有连接目标手机进行安装或运行验证。编译通过不等于设备兼容或收益已验证。
出现异常时通过越狱环境禁用本插件并卸载；不要为此反复重启系统服务。
关闭前台 App 或总开关不等于主动恢复该 App 已复制的网络会话配置。

## 构建

依赖 Xcode iPhoneOS SDK、RootHide Theos、ldid、dpkg。
CI 固定 Theos 及其子模块版本，并从 Theos iOS 16.5 SDK 下载经 SHA-256 核对的 Preferences 链接描述，
构建 arm64 / arm64e 主二进制；本集成分支仅打包 RootHide 格式，附带原样 arm64e 高刷模块。手动构建需使用包含 Preferences 的 SDK，
或与 CI 一样将该链接描述放入 `work/frameworks/Preferences.framework/Preferences.tbd`。

```sh
export THEOS=/path/to/roothide/theos
make package FINALPACKAGE=1 THEOS_PACKAGE_SCHEME=roothide
```

GitHub Actions 自动检查动画倍率边界、滤波响应/声道独立/非有限数恢复及包内无电源写入/温控接口，
并编译和检查动态库与设置面板。输出附有提交号、构建信息和 SHA-256。
首版以 prerelease 发布，实机验证尚未完成。

## 实机验收

1. 确认本 RootHide 包在对应注入环境加载，设置面板、总开关和单项开关有效；高刷或总开关变更后重载 SpringBoard 并重开 App。
2. 检查 0、0.1、0.5、2、10 级动画，开合 App/文件夹/应用内导航；三个等级分别修改并验证互不影响。
   文件夹开合在各等级应保持原速；对比有阶段延迟的 App 转场，观察是否仍有明显停顿。
   分别验证按键/轻点/抬起唤醒、解锁手势中途取消及完成、关闭开关、减弱动态效果、连续锁屏解锁。
3. 分别手动开启/关闭低电量模式，验证进入/退出王者荣耀、锁屏、解锁及切换插件设置不改变该状态。
   充电时系统自身可能关闭低电量模式；这由 iOS 管理。
4. 同一地点、同一网络分别禁用/启用插件，记录延迟分布、断流次数；
   断网后观察支持的 URLSession 请求能否等待恢复，不把 DNS/路由器问题归功于插件。
5. 相同亮度、信号和使用负载下比较电量变化，至少区分待机与使用阶段。
6. 兼容的 RemoteIO 测试播放器分别验证 float32/int16、单/双声道、44.1/48 kHz，
   检查音乐、通知、录音、电话、蓝牙切换，确认无爆音、回音或麦克风变化。

## 开源调研与来源

- [Relaxin](https://github.com/owngoal-dev/Relaxin)：确认 RootHide 架构及支持系统。
- [RootHide Theos](https://github.com/roothide/theos)：使用其构建与打包方案。
- [Relaxin blacklist lookup](https://github.com/owngoal-dev/Relaxin/blob/f44e0acfef4453989381736e0c86b9c14e7ea045/Vendor/Dopamine/BaseBin/libjailbreak/src/roothider/blacklist.m)：核对 RootHideConfig.plist 的路径及 appconfig 布尔值语义。
- [Speedster](https://github.com/Hoangdus/Speedster)：参考其动画挂钩位置；未复制其偏好设置或固定响应值。
- [Powercuff](https://github.com/rpetrich/Powercuff)：调研低电量/温控机制；未采用温控模拟或复制代码。
- [Theos LowPowerMode headers](https://github.com/theos/headers/blob/master/LowPowerMode/_PMLowPowerMode.h)：核对低电量模式接口及异步完成回调。
- [Immortalizer](https://github.com/sergealagon/Immortalizer)：核对 SpringBoard 前台变化挂钩，未复用其后台保活实现。
- [EQE](https://github.com/rweichler/EQE)：上游说明当前源码不公开，未打包其二进制或使用其代码。
- [Audio EQ Cookbook](https://www.w3.org/TR/audio-eq-cookbook/)：peaking EQ 双二阶滤波器公式。
- [Apple waitsForConnectivity](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/waitsforconnectivity)：网络等待机制边界。
- [Apple RemoteIO](https://developer.apple.com/documentation/audiotoolbox/kaudiounitsubtype_remoteio)：应用侧输入/输出音频单元。

本项目源码采用 GPL-3.0-only。工具链和系统框架适用各自许可。
