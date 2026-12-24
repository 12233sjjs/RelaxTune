## 0.5.43 — spring settlingDuration double-scale guard (test)

- Track per-`CASpringAnimation` when FCU has rescaled any spring physics parameter. If `duration` is subsequently read from that animation's `settlingDuration`, keep the already-accelerated value and record its native equivalent for repeat restoration instead of multiplying by the multiplier again.
- Explicit durations still scale; spring animations without the marker retain the original behavior. No multiplier, thermal, scroll, preference or timer policy changes.
- Native `settlingDuration` getter is only read for marked springs. Device frame-time measurement is still required; this patch corrects the mathematical double-scale path, not a guarantee against all animation stutter.

## 0.5.42 — preference fault isolation (test)

- Catch Objective-C exceptions at the FCU preference-notification boundary; keep the last fully published immutable snapshot and always release the writer lock.
- Treat non-finite `BalancedPower` NSNumber values as invalid/default-normal; preserve finite legacy bool conversion and exact smart value `2`.
- Add invalid root/type/duration, notification exception, recovery-after-valid-refresh, and delayed-scroll-keyPath regression coverage.
- Include a matching optional network package at the same version. Animation-group child traversal remains unchanged pending UIKit/device evidence; no device validation claim.

## 0.5.41 — FCU stability hardening (test)

- Repair an FCU-scaled duration at `CALayer addAnimation:forKey:` when a scroll keyPath (`bounds`, `bounds.origin`, `bounds.origin.x/y`) was assigned after `duration`; this is a single commit-boundary check, not a frame callback.
- Validate FakeClockUp preference values as `NSNumber` and finite numbers before reading them; malformed values fall back to the existing defaults and are never rewritten.
- Preserve repeat-duration restoration, thread-local forwarding, thermal/saving policy, scroll exclusions, and the unresolved `settlingDuration` source boundary. No device CPU/FPS or compatibility claim.

## 0.5.40 — FCU light paths (test)

Skip timing policy reads for zero spring velocities, damping and stiffness; preserve signed zero and alias forwarding. Bypass redundant policy reads during thread-local duration restoration. Keep late repeat records and mutable key-path checks for nonzero inputs. No timer, thermal or speed policy changes. The source of a duration derived from settlingDuration cannot be inferred from a setter; no heuristic correction. No device CPU or FPS claims.

# 0.5.39 TEST：补齐弹簧动画公开初速度时间缩放

- 为 iOS 公共 `CASpringAnimation.initialVelocity` 补上与既有时长、阻尼、刚度相同的时间轴缩放关系：`v' = v / m`，避免初速度仍按原速而其他弹簧参数已变速。
- 保留历史 `setVelocity:` 入口；用按对象/线程隔离并在异常时恢复的转发标记，防止公开与兼容 setter 相互转发时重复缩放。
- 不判断 `duration` 是否由已缩放的 `settlingDuration` 派生；被动 setter 无法知道数值来源，可能出现重复缩放/提前截断的边界，需设备调用路径证据，不以数值启发式猜测。
- 沿用现有倍率下限、滚动 keyPath 豁免、开关/名单、模式与温控门控；不修改 Adaptive120，不推断或改写 `settlingDuration` 来源。
- 独立数值轨迹、Logos 生成/语法和回归负控用于验证策略；无 UIKit 真机、冷/热启动帧时间或卡顿修复证明。该补丁补齐一个可证实的连续性缺口，但不宣称它就是启动顿帧根因。

# 0.5.38 — 移除桌面淡化实验

- 删除桌面淡化注入代码、偏好开关、屏蔽名单编辑器及其通知路径。
- FakeClockUp 动画调速、Adaptive120/运行模式和其余设置保持不变。
- 安装升级后建议重载 SpringBoard；历史保存的淡化偏好不再读取或修改。

## 0.5.37 TEST：应用侧注入改为可选模块

- 默认包装机后，普通应用进程不再加载任何本插件的库：主包不含 RelaxTuneNet.dylib 与其过滤器，`before-package` 在打包阶段移除该模块。
- 新增独立可选包 `com.12233sjjs.relaxtune.net`，只有主动安装的用户才会在应用进程获得 socket 与 NSURLSession 钩子；该包依赖主包同版本。
- 桌面库、FakeClockUp 引擎、三档模式、温控与回收逻辑均未改动；主包负载与 0.5.34 一致（2 个 dylib、23 个文件）。
- 未在真机验证应用冷启动、注入延迟、耗电或网络行为；未测量可选模块的实际收益。

## 0.5.36 TEST：拆分注入，普通应用不再加载桌面库

- 新增 RelaxTuneNet.dylib，只含 socket 与 NSURLSession 钩子，过滤器仅 com.apple.UIKit；应用进程启动只读 Enabled、Network、TCPNoDelay 三个键，不再注册桌面、温控或回收相关通知。
- RelaxTune.dylib 过滤器收窄为 SpringBoard 与 SpringBoardOutofCallUI，移除 Network.x、NSURLSession 钩子和应用分支；桌面加速、视觉调暗、温控、回收逻辑与 0.5.34 一致。
- FakeClockUp.dylib 过滤器与引擎不变。普通应用不再映射桌面库与动画引擎。
- 未改变动画倍率、三档模式语义、温控阈值、依赖或冲突声明。未在真机测量应用冷启动、常驻内存、注入延迟或耗电；拆分仅在源码与静态检查层面完成。

## 0.5.34 TEST：减少动画路径与图标检查中的重复调用

- 按 UTF-16 长度预筛滚动路径，仍精确匹配四个键；每次重新读取 keyPath。常见非候选路径减少比较，bounds 本身会多一次长度读取。
- 桌面图标标识通过类型、长度及 SpringBoard 排除后，一次读取最多 255 个 UTF-16 单元到局部缓冲，不跨次缓存。保留逐字符校验、排除名单、锁屏及温控判定。
- 未改功耗模式、倍率、注入范围、后台任务或网络。对照测试只计算调用次数，不代表真机 CPU 或续航改善。

## 0.5.33 TEST：按热状态调节插件负载

- 保留 BalancedPower：0/关/未设置为性能，1/开为节能，新增 2 为均衡。均衡仅在 Nominal 调速，性能沿用严重发热保护，节能不调速。只影响后续动画，不控制系统主频或刷新率。
- 可选回收默认关闭。性能 30 秒，均衡 120 秒并降为后台优先级，节能停用。仅需要回收时订阅锁屏和热通知；锁屏、状态读取失败或达到热阈值时暂停，恢复后重新判断。waitpid 可能竞争其他组件的子进程状态，建议保持关闭。
- 不监听触摸，不检测阅读行为，不更改网络和注入范围。锁屏通知兼容性、频率、续航、温度和流畅度未真机验证。回退到 .32 前请先选择性能或节能，否则旧版会把 2 当成省电。

## 0.5.32 TEST：收窄动画加载与降低空闲工作量

- FakeClockUp 的安装过滤器从 UIKit 改为 SpringBoard、WidgetRenderer 基础 ID 和 -Default、-CarPlay、-Activities。主库过滤器不变，普通应用继续使用原有网络功能。历史供体原封保留，仅以实际打包过滤器为准。
- 原有宿主、模式、温控和滚动判断不变。精确 0.2 / 0.4 秒也复用不可变时长记录（新增两个常驻指针），不对相邻浮点数取整。主开关关闭且只有网络通知时，主队列合并后跳过偏好同步与安装检查；重启用仍完整读取。
- 可选僵尸回收默认关闭，开启后轮询由 5 秒改为 30 秒（允许合并 3 秒），回收可能推迟；省电模式仍暂停。waitpid 仍可能与其他组件竞争，建议保持默认关闭。
- iOS 16 各版本的小组件标识未逐机核验，名单外的渲染进程和扩展可能保持原速。遇到差异请回退 .31。未做真机 CPU、RSS、功耗或流畅度测量。

## 0.5.31 TEST：视觉类解析与休眠安装队列减负

- 桌面淡化路径缓存成功解析的三个固定 Class（Scale/Crossfade 动画器、应用图标）。未缓存解析失败、方法签名、图标/锁屏状态或资格结果；原安全检查与系统动画回退仍保留。优化只适用于启用桌面淡化的相关查询。
- FakeClockUp Hook 尚未安装时，非主线程先按当前配置和已缓存温控状态筛除不适用请求；适用的待检查请求合并到主队列。主线程执行时再次读取最新状态，清理 queued 标志后才复查，保留最终状态变更不丢失。
- 未改变动画倍率、时长恢复、滚动豁免、模式、温控观察者、ZombieReap、注入过滤范围或安装文件。新增固定 Class 缓存约 24 字节静态指针空间；队列计数/类查询计数仅证明机制，不是 RSS、堆分配、CPU 时间或续航实测。
- 本版为 TEST 候选；无真机 CPU、内存、温度、电量或帧率测量，不自动安装。测试分支不发布 Release。见 `cpu_memory_scope.py` 与配套回归报告。

## 0.5.30 TEST：FCU 原速旁路与关闭状态轻量化

- FCU 倍率为 1.0、手动省电或配置关闭/不适用时跳过无效动画调速处理；保留旧时长记录清理、重复动画恢复和 Spring 动画 TLS 转发保护。倍率变化与温控仍由原配置门控。
- 普通 App 的主开关关闭时启动仅读取 Enabled；关闭期间定向网络通知只同步偏好域、不读网络键；重新开启/旧式完整通知仍读取最新网络配置。
- 未改 RootHide/UIKit 注入过滤、滚动豁免、手动模式、温控策略、ZombieReap 或安装文件清单。Portable/Logos 测试不等于原生 Objective-C 或真机性能测量；无内存、耗电、温度、帧率收益声明。
- 仅独立测试分支与 Actions 包；不改 main、不发 Release、不自动安装。

## 0.5.28 TEST：按需安装动画 Hook

桌面及受支持的小组件进程在引擎关闭、禁止桌面加速、手动省电或严重过热时延后首次安装与时长缓存初始化。保留偏好与温度监听，恢复后在主线程复核；已安装后不卸载。主库同批桌面和模式事件只同步一次。未改变注入范围、动画倍率、滚动策略或温控阈值；不代表真机内存或功耗实测。

## 0.5.27 TEST：深度轻量化

- 每次动画设置只取一次 8 字节原子配置快照；写入串行合并，温控仍独立、实时生效。同一个弹簧动画向父类转发时跳过重复分类和时长记录检查，保留重复动画恢复和滚动豁免。
- 设置按网络、桌面、手动模式和主开关分流：主库网络事件读取 2 个设置键、桌面事件读取 2 个（启用且打开淡化时再读名单，共 3 个）、模式事件读取 1 个；启动、主开关及旧广播仍完整读取。独立 FCU 的模式事件只读模式键，FCU 自身设置事件只读自己的配置文件。为路由新增 Darwin 通知订阅（普通 App 3 个、SpringBoard 4 个），未新增线程或定时器；会多占少量常驻 observer 状态，净内存/CPU变化未经真机测量。
- 已安装的网络功能直接跳过安装准入；关停后已有拦截点仍实时透传。符号解析失败仍可重试。
- 桌面淡化按目标应用图标的 `applicationBundleID` 忽略大小写匹配；不能确认目标、签名不兼容、状态异常或开启减少动态效果时保留原动画。并非所有 iOS 版本或转场都有该接口，需真机确认。
- 保持手动双模式、原动画倍率、5 秒可选回收周期、注入范围及音频/高刷移除状态。更新后重载 SpringBoard 并重开 App 和设置，旧进程不认识新通知。操作次数不是内存、帧率、耗电或温度实测。

## 0.5.26 TEST：主库按进程读取设置

- 主库普通 App 每次加载读取 3 个键，SpringBoard 读取 4 个；总开关和桌面淡化同时开启时读第 5 个键（屏蔽名单）。移除 6 个失效的动画状态与偏好读取；不迁移或删除旧值。
- 只合并主队列尚未执行的重复设置请求；读取期间再收到通知会另外读取。独立 FakeClockUp 的通知及进程范围不变。
- 复用 4 个常用时长的原值记录，保留重复动画恢复。设置页改正为实际时长系数最低 0.65、最快约 1.54 倍，不改变速度。
- 读取键数、装箱请求不等于真实内存收益；未进行真机、温度、耗电或帧率测试。不恢复内置高刷、音频或 MemTrim。

## 0.5.25 TEST：移除未编译的音频源码

- 删除生产目录中的 `Audio.x`、DSP 源码和旧音频资源；从设置状态中移除 `RTAudio` 并停止读取旧 `Audio` 偏好，不迁移、不回写历史值。
- DSP 保留为 sanitizer 测试 fixture，不进入生产构建；主注入及 FCU 小组件兼容范围不变。
- 仅减少一次设置加载偏好读取。未测量设备内存或性能，不宣称实际内存收益；未安装、未发布。

## 0.5.24 TEST：减小动画加速与原速切换的速度落差

- 仅调整实际编译的 FakeClockUp 运行时倍率：沿用原有时长偏好读取和范围校验，运行时把过激的倍率下限收敛到 0.65（默认最快约 1.54×），更温和的用户倍率保持原样；不回写或迁移用户偏好。
- 这不是在单个已播放动画中途渐变改速：Core Animation 已启动的动画不被追改。它通过降低加速幅度，减轻后续动画在加速与原速路径间的落差；原来的 App 原速、正常/省电模式、FCU开关/名单、滚动豁免、重复动画恢复与温控门控保留。严重/临界温控仍即时回到原速。
- 设置页显示/保存的仍是用户选择值；当保存的倍率低于 0.65 时，运行时实际取 0.65。因此更强的加速值会按上限软化，但不会改动旧值；大于或等于 0.65 的倍率不变。
- 不加定时器、线程、偏好键或动态热路径状态，不碰高刷模块（其已在 .23 删除）。本测试版不承诺真实帧率、温度、功耗或流畅度变化；CI原生夹具/变异控制不等于真机UIKit验证。
- 仅新 TEST 分支及 Actions；不改 main、不发 Release、不自动安装。见 [测试包和回退说明](docs/ANIMATION-TRANSITION.md)。

## 0.5.23 TEST：移除内置120Hz供体模块

- 基于已审的.20固定提交；不合并未提交的.21 adaptive尝试。删除生产ProMotion120二进制/专用Filter、Refresh.x自动loader、RTHighRefresh字段/读取、HighRefresh UI和刷新回调。
- 已保存的HighRefresh用户值只休眠，不读取、不删除、不迁移、不写入；关闭插件后系统/其他插件仍可自行决定刷新率。
- 保留RootHide构建条件、主注入filter、Enabled、FCU手动模式/滚动和温控、网络按需hook、桌面淡化、其他偏好和FCU独立冲突。仅删除5项高刷模块冲突。
- 旧.20 provider仅作为冻结测试输入，不进入包；当前源码/包需双重检查无重命名provider、专用filter及加载token。
- TEST branch/Actions only; no main/tag/Release/device install. No device temperature/Hz/energy or battery result is claimed. Rollback to audited .20; see docs/REMOVE-120HZ.md.

## 已撤销的0.5.22本地移除候选（未构建、未交付）

- 从生产包彻底删除供体 `RelaxTuneProMotion120.dylib` /专用Filter、`Refresh.x`自动加载器、`HighRefresh`设置项和运行时字段；本版不加自适应替代、不伪造温度、不改变iOS温控。
- 既有用户域`HighRefresh`仅作dormant legacy值：不读取、清除、迁移或写入；回退到旧包时原偏好仍可见。主过滤器、FCU/手动模式/滚动、网络、桌面淡化及热状态处理保持原样。
- 移除供体专属Conflicts和“保留高刷”错误文案；FCU专属冲突仍在。冻存在测试基线中的原provider仅用于否定对照，不能进入本版DEB。
- 新TEST分支/Actions只构建RootHide测试包，不改main、不发Release、不自动安装。CI需证明旧测试继续运行且生产包递归无provider、filter或loader残留。
- 本版未做设备实测；不承诺硬件不再显示高刷新、不量化发热改善或耗电差异。安装升级后重载SpringBoard并重开设置/App；可回退0.5.20 TEST包。

# 0.5.20 TEST — bounded runtime initialization trimming (2026-12-08)

- Baseline .19 8e1c6f0. FCU keeps exact UI/host-bundle/SpringBoard/WidgetRenderer
  classification, but returns before hooks/preferences/observers for ordinary apps
  and extensions. Desktop hooks, thermal protection, both modes, scroll and repeat
  restoration remain unchanged; filters and dylib injection are NOT removed.
- Install desktop fade only when Enabled && ReduceHomeScreenFade; independent
  per-class CAS, missing/invalid classes leave retry possible. Existing settings
  notification requests installation after reloading. No unhook; all live safety
  checks, original forwarding and opt-in defaults remain intact.
- Remove only redundant Network ctor. Tweak already loads settings and installs
  socket hook after observer registration; Refresh remains byte-identical. Main
  library startup reads 3 -> 2 for ordinary apps, no cached settings, no notification
  coalescing and no high-refresh provider/keepalive changes.
- Four production source changes; FCU provenance only version/source SHA updated.
  No default/UI/policy/filter changes, background killing, MemTrim or thermal bypass.
- Actual-source native fixtures/compiled targeted mutations plus historical guards;
  generation/static/operation counts are not iOS, MB, CPU, FPS/Hz or energy proof.
- New test branch/Actions only; no main/tag/Release/install. See RUNTIME-TRIM.md.

# 0.5.19 TEST — lazy optional network hook installation (2026-12-07)

- Baseline .18; only Tweak.x, Network.x and two Settings.h declarations change
  production code. URLSession's two configuration hooks are installed once only
  when Enabled && Network; socket once only when Enabled && TCPNoDelay. Preserve
  app eligibility and explicit SpringBoard exclusion, and keep the two policies
  independent. Missing socket symbol leaves installation retryable.
- The existing preference notification reloads before requesting installation.
  Retain each hook after first installation; disabling leaves live-gated native
  behavior, never unhook/repatch. Fully reopen the process for a clean no-hook A/B.
- Defaults stay Enabled=true, Network=true, TCPNoDelay=false. Thus the default
  benefit is skipping the unused socket hook, NOT removing URLSession hooks,
  injector/library mappings, high-refresh keepalive or FCU hooks.
- Keep original socket/TCP/errno and configuration forwarding policy, settings,
  all high-refresh inputs/loader/filter, FCU, desktop fade and thermal protection.
  No new observer/timer/daemon, background killing, power/thermal bypass or MemTrim.
- Add pinned .18 exact transforms, real-Logos lifecycle fixtures and compiled
  targeted controls. Counts are NOT MB, CPU, FPS/Hz, thermal/energy or device proof.
- New TEST branch/Actions only; no main/tag/Release or automatic install.
  Respring and fully reopen Settings/apps; see docs/LAZY-NETWORK-HOOKS.md.

# 0.5.18 TEST — desktop fade query hot-path cleanup (2026-12-07)

- Baseline .17; only VisualDimming production code changes. Use compile-time
  selectors and a stack SEL array instead of string-to-selector conversions and
  a temporary NSArray literal on the experimental desktop fade path.
- Preserve every runtime signature check, target-icon restriction, exact-class
  guard, live lock getter, exception fallback, preference and Reduce Motion gate.
  Never cache the ABI verdict, lock state, manager or method implementation.
- ReduceHomeScreenFade remains opt-in and OFF by default; the disabled path is
  unchanged. No promised benefit when this feature is off. No new UI/defaults.
- Original ProMotion120 1.0.15-1, loader/filter/keepalive, FCU and app/scroll timing
  remain byte-identical in source/inputs. Do not claim this fixes app scrolling,
  high-temperature throttling or system Low Power Mode refresh policies.
- Added pinned-source native mocks, operation-count comparison and targeted
  compile-success controls. These are NOT CPU, FPS, Hz, energy or device proof.
- New TEST branch/Actions only, no main/tag/Release or automatic install. Respring
  and reopen apps after upgrade; see docs/TRANSITION-HOTPATH.md for A/B limits.

# 0.5.17 TEST — manual normal / power-saving modes (2026-12-07)

- Replace the balanced switch with a mutually exclusive segmented selector.
  Keep BalancedPower as storage: false/0 normal, true/1 saving; absent defaults
  to normal. Preserve explicit old choices and all other stored preferences.
- Normal: native app timing; desktop/WidgetRenderer uses original FCU controls,
  with serious/critical thermal suspension. Saving: all new FCU timing native,
  and suspend the optional five-second zombie timer without overwriting its value.
- No system Low Power Mode prerequisite or automatic mode switching. Remove its
  FCU getter and observer; retain event-cached desktop thermal protection.
- Both modes retain .16 conditional association accesses, scroll exemptions,
  repeat restoration, TLS/finally and exact high-refresh provider/keepalive.
- No new timers, MemTrim, background killing, temperature spoofing or LPM writes.
- Static/native-mock evidence is not device energy/FPS, UIKit or signing trust.
  New TEST branch/Actions only; no main/tag/Release/automatic installation.
- See docs/POWER-MODES.md; respring and reopen Settings/apps after upgrade.

# 0.5.16 TEST — reduce redundant FCU record access (2026-12-07)

- Baseline 0.5.15, with no preference/UI/default changes or new timers/observers.
- Avoid nil-to-nil associated-record writes on native-duration paths; actual stale
  records are still invalidated before any later repeating-animation restore.
- Nonrepeating CALayer additions skip the unused original-duration lookup.
- Preserve spring superclass forwarding, formulas, repeat guard, TLS and finally.
- Retain exact high-refresh loader/provider/filter, keepalive and LPM behavior.
- Compare real Logos hooks with a fixed .15 source using isolated association
  counters; operation-count reduction is NOT measured CPU/energy/battery savings.
- Retain all old native suites/controls; no mock is iOS/AMFI/PAC/120Hz acceptance.
- New TEST branch/Actions only; no main/tag/Release or automatic installation.
- See docs/FCU-LOW-OVERHEAD.md; respring and fully reopen apps after installation.

# 0.5.15 TEST — bounded balanced power; forced refresh retained (2026-12-06)

- Baseline 0.5.14; preserve scroll exemptions/finally restoration and Chinese panel.
- New BalancedPower defaults ON, without migrating or rewriting prior preferences.
- Keep the exact ProMotion120 loader/provider/filter and startup/restart semantics;
  plugin BalancedPower does not suppress the donor or its display-link keepalive.
- In balanced mode, ordinary apps retain native FCU timing. Desktop/WidgetRenderer
  keeps eligible FCU acceleration except during public LPM or serious/critical heat.
  Official notifications update cached atomics; no per-setter OS queries or polling.
- Suspend only the opt-in SpringBoard zombie5s timer; OFF restores old saved policy.
  This timer was already off by default, so no default5s wakeup savings claim.
- No MemTrim, daemon, preference writes, background killing, LPM/thermal spoof,
  guessed donor control or dlclose. Forced120 and battery savings are not measured.
- See docs/BALANCED-POWER.md. New TEST branch only; no main/tag/Release/install.
- After installation, respring and fully reopen apps. Static/native-mock tests do
  not prove real iOS animations, trust, refresh rate, thermal behavior or energy.

# 0.5.14 TEST — FCU scroll-timing compatibility (2026-12-05)

- Based on 0.5.12; NO MemTrim, helper, maintainer script or daemon.
- Rebuild only FakeClockUp as an explicitly credited derivative of upstream 753f093.
- Known bounds/origin CA property animations keep native spring parameters/duration;
  no UIScrollView bounces/inertia/refresh/delegate changes. Other timing remains FCU.
- Finally-safe repeating-animation restore; clear stale duration on new protected input.
- Existing Chinese UI, process lists, settings, ProMotion120 and other modules retained.
- See docs/SCROLL-STOP-COMPATIBILITY.md for property-vs-owner and late-keyPath/group gaps.
- TEST CANDIDATE ONLY: static/macOS mocks are not iOS/WeChat/dyld/PAC/AMFI acceptance.
- Install then respring and quit/reopen WeChat for same-gesture A/B; no main/Release.

# 0.5.12 — single integrated entry, retain Simplified Chinese UI (2026-12-05)

- Remove only `Library/PreferenceLoader/Preferences/FakeClockUp.plist`; retain the internal `cc优化系统 → FakeClockUp 动画设置` action and the explicit RootHide bundle/controller bridge unchanged from 0.5.10.
- Import the exact 0.5.11 Chinese preference executable (`635b5568d068f08b905ff1ed3399df746acbabbc7a3d446ee8d7d6f5c53d3a37`). It changes only 47 UI constants per architecture and derived CodeDirectory page digests, not instructions, keys, values, application policy or defaults. Preserve the seven retained unmodified donor files (including the original engine), ProMotion120 1.0.15-1 and all non-animation production implementations.
- Remove the stale in-panel sentence advertising the standalone entry. No preference migration/reset, automatic respring or extra installer scripts. Preserve Apache-2.0 and authorship; manifest keeps the original nine-file provenance separately from eight retained active donor-derived files, and marks the removed entry and modified UI explicitly.
- Include deterministic localization tools, pinned original binary and independently checked byte-boundary/mutation gates. Build on a new GitHub branch; do not merge main or publish a Release. Source/native-fixture/CI evidence does not establish real iOS Settings navigation, AMFI/PAC, layout, animation/FPS or power acceptance. Respring and fully quit/reopen Settings after upgrade.

# 0.5.11 — local Simplified Chinese preferences (2026-12-05)

- Local-only package localized the original FakeClockUp preference UI and 19 speed labels; original animation engine and all other functional binaries retained. No GitHub upload/CI was performed for that version. This 0.5.12 branch includes the exact localized binary plus reproducible patch sources; 0.5.11 still had the standalone entry.

# 0.5.10 — explicit RootHide FakeClockUp settings bridge (2026-12-05)

- Fix the nested settings entry in RelaxTunePrefs: resolve the installed FakeClockUp bundle with `jbroot`, explicitly load it with error reporting, validate its principal controller, preserve specifier/parent/root context, and navigate through Preferences' native push API. Do not rely on top-level PreferenceLoader entry conversion inside another controller's Root.plist.
- Present a concrete fallback reason for nil bundle/error, and preserve available NSError domain/code/userInfo and resolved path for device-side diagnosis.
- Preserve all nine original FakeClockUp donor files byte-for-byte and mode-for-mode, the standalone top-level entry, ProMotion120 1.0.15-1, every other production module/default and saved preference. No extra standalone FakeClockUp installation is required or allowed.
- Add actual-handler native fixtures with pre-fix and mutation controls; these do not establish real Settings navigation or device dyld/PAC/AMFI trust. After upgrading, respring and fully quit/reopen Settings. No claim of device acceptance until tested on the supported iOS 16 RootHide/Relaxin environment.

# 0.5.9 — original FakeClockUp engine replacement (2026-12-05)

- Replace, rather than extend, the RelaxTune animation engine with the exact FakeClockUp 1.0.0 dylib and settings bundle supplied by the user (DEB SHA-256 `87068cbebbdfc44a10fee7a9f02f9cfbce95f363c162bdd0715a3b9c8ad15e14`). Preserve all donor Library files byte-for-byte, including filter, preferences, resources and Apache-2.0 license.
- Remove `src/Animation.x` from the main build and remove its installer call. Historical animation sources and fixtures remain for reference, not as validation of the new binary engine. No old UIView, SBF or Core Animation timing hooks are installed by RelaxTune.
- Replace old 0–10/wake/unlock controls with the donor's original settings entry. FakeClockUp uses its own enable switch, timing semantics and per-App list; the renamed RelaxTune feature switch does not disable it. Do not translate or reset stored preferences. The retained old exclusion list applies only to the unchanged desktop-fade experiment.
- Preserve the original ProMotion120 1.0.15-1 provider and all non-animation implementations/defaults. Add package conflicts with standalone FakeClockUp versions to prevent duplicate ownership or hooks.
- Source/static checks and CI inspect exact donor bytes and retired-engine absence. No real iOS device installation, settings-navigation test, hook coexistence, PAC/AMFI trust, frame-time/FPS or battery/thermal acceptance is implied. RootHide/Relaxin iOS 16 only.
- See `docs/FAKECLOCKUP-REPLACEMENT.md` and `third_party/fakeclockup/` for provenance, license and integration boundaries. Historical sections below describe their respective old engines, not current 0.5.9 behavior.

# 0.5.8 — bounded direct Core Animation timing (2026-12-05)

- Add a direct `CALayer -addAnimation:forKey:` timing path, informed by the user-supplied FakeClockUp 1.0.0 package: accelerate only one-shot `CABasicAnimation`, `CAKeyframeAnimation` and `CATransition` instances whose source duration is 0.12–1.0 seconds.
- Add a copy and adjust its duration, leaving the caller-owned animation unchanged. Preserve repeat-count/repeat-duration animations, animation groups, spring animations, SpringBoard-owned animations, and layer additions made inside existing UIKit/property timing scopes.
- Reuse existing master/animation switches, excluded-app policy, Reduce Motion gate and acceleration preference. Do not change timing formula, curves, spring parameters, folders, wake/unlock behavior, stored preferences, desktop fade or ProMotion120 provider.
- Add native Logos Objective-C fixtures for class/range/repeat/gate/context behavior and a fixed 0.5.7 negative control. A fixture or successful package build is not an iPhone performance measurement.
- The supplied package and its public Apache-2.0 upstream implementation are documented in `docs/ANIMATION-CORE-REFERENCE.md`; no third-party binary or source code is copied. See the corresponding CI and delivery record for actual results.
- No target-device install, frame-time trace, visual A/B, power/thermal or long-term stability test has been performed; no claim that all reported stutter is solved.

# 0.5.7 — independent completion-stage handoff (2026-12-04)

- Give completion-launched animation stages their own UIKit/property timing ownership, even when the original implementation finishes synchronously. Prevent a finished parent depth or spring forwarding bypass from suppressing the next stage's existing acceleration.
- Snapshot thread-local timing state when the completion actually executes, clear only the UIKit/property timing depths and forwarding bypass for user continuation code, then restore the invocation context in `@finally`. Preserve callback arguments, nil, exception propagation and synchronous/asynchronous delivery; add no dispatch, waiting, duration clamp or completion rescheduling.
- Preserve animations-block inheritance, acceleration formula, 0.12–1.0 second eligibility, curves, spring parameters, folder/wake/unlock policy, all preference keys/defaults/stored values, desktop fade and exact ProMotion120 1.0.15-1 provider.
- Add real Logos-generated Objective-C regression fixtures for chained stages and an ae4a67e old-source negative probe. Actual execution/build results belong to the corresponding Actions run and delivery manifest; a fixture is not a private SpringBoard renderer or an iPhone performance test.
- This is a scoped timing-consistency optimization requested after user feedback, not a confirmed diagnosis of all observed stutter. No target-device installation, panel-Hz/FPS, frame-time, power, thermal, PAC/AMFI or long-term stability acceptance has been performed.

# 0.5.6 — ProMotion120 1.0.15-1 update (2026-12-04)

- Replace the embedded RootHide/arm64e ProMotion120 1.0.14-1 provider with the exact user-supplied 1.0.15-1 binary, without patching its code or signature. DEB SHA-256: `aeae08028cc92ff437cfd40079bd006e88a47e24b617831215ca2da086f8dfed`; provider SHA-256: `6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07`.
- Preserve the 0.5.5 animation/transition fixes and all other feature implementations, preferences and defaults. Preserve the main injection scope and deliberately nonmatching helper Filter.
- Continue loading only when both `Enabled` and `HighRefresh` are true at process startup. Restart SpringBoard and reopen target apps after changing either switch; no live unhook/dlclose is attempted.
- This is a Theos source rebuild with an unmodified third-party provider, not a byte reproduction of the historical 0.5.1 binary-patched DEB in `dist/`. Old `dist/` audits do not cover this new build. See `docs/PROMOTION120-1.0.15.md` and the corresponding Actions run/delivery manifest for actual validation.
- No device install, PAC/AMFI trust-chain validation, panel-Hz/FPS, battery/thermal or game-pacing measurement has been performed. Do not infer runtime or performance guarantees from static checks or mock fixtures. RootHide only; not standard rootless.

# 0.5.5 — transition timing ownership and hot-path work (2026-12-01)

- Resolve duration and delay together from one local activation/Reduce Motion/acceleration decision, with one speed calculation. Do not cache accessibility, lock state or preferences across calls. Keep all timing bounds, curves, spring parameters and stored levels.
- Make nested public springs with OverrideInheritedDuration own their timing even when the native spring implementation does not re-enter the hooked regular UIView selector. Preserve ordinary inherited nesting and the internal-forwarding bypass; test both direct and delegating native implementations.
- Add an old-source probe for commit 5009d01: expect a controlled timing-mismatch result from the direct native spring fixture, while the current implementation must pass. Run actual Logos-generated Objective-C fixtures; source assertions alone are insufficient.
- Treat main level 0 as native passthrough, preserving the original SBF export object and skipping extra conversion. This deliberately tightens zero-level semantics; it is not claimed identical to the old source-speed normalization/object identity for every private original implementation. Do not rewrite user preferences.
- Reuse the current acceleration decision in the SBF factory. Leave the high-refresh provider, injection filter, network/manual kernel modules, folder exceptions, independent wake/unlock defaults and default-OFF desktop fade experiment untouched.
- No iPhone device installation, frame-time trace, hitch measurement or visual A/B has been performed. Reduced fixture query counts and corrected code-level timing are not proof that the reported device stutter is fixed. CI/package completion must be checked in the corresponding Actions run and delivery manifest; no main merge, tag or GitHub Release is implied.

# 0.5.4 — optional experimental home-screen fade policy (2026-11-30)

- Add a separate `ReduceHomeScreenFade` preference, OFF by default. Only attempt to suppress the native home-screen fade for recognized SpringBoard App-icon zoom animators; this is a Boolean policy, not a calibrated opacity percentage.
- Gate by the master switch, process animation exclusion and Reduce Motion. Require recognized dynamic animator and App-icon classes, compatible method signatures and all three lock/unlock states to be known false; unknown interfaces and exceptions preserve native behavior.
- Do not hook global UIView alpha, CALayer opacity, App snapshot crossfades, backlight or all black overlays. Do not change the existing acceleration formula, animation source, target-app exclusion semantics, high-refresh provider or manual kernel script. Do not resume the cancelled per-App launch-transition exclusion research.
- Add isolated macOS Objective-C fixtures with invalid-ABI, missing-interface, inherited-method, lock-state and non-SpringBoard negative modes. CI must actually execute these and build/inspect the RootHide package before an artifact is handed off; source checks alone are not runtime verification.
- Experimental and NOT validated on iOS 16.6.1 hardware. No device install, visual A/B or guarantee of removing all dimming. Use the Actions result and the delivered package checksum as the build evidence; no tag/Release or main update is implied.

# 0.5.3 — animation phase consistency fix (2026-11-30)

- Scale independent `UIViewPropertyAnimator` instances created while another UIKit animation block is being evaluated. Previously, the shared nested-animation depth guard left these independent animators at native duration while the enclosing eligible animation was shortened, producing mismatched phase timing.
- Honor `UIViewAnimationOptionOverrideInheritedDuration` for nested UIKit animation blocks: explicit independent durations and their delays follow the configured acceleration. Ordinary nested blocks continue inheriting UIKit's parent duration unchanged.
- Keep the existing acceleration range, duration eligibility bounds, spring settings, curves, accessibility/exclusion gates, folders, wake/unlock defaults, high-refresh provider and all non-animation features unchanged.
- Regression evidence: the macOS Logos/Objective-C fixture fails on the b334a44 baseline for the explicit nested-duration override, then passes after the fix. The fixture also checks nested independent property animators and a native-inherited-duration negative case.
- No iPhone/iOS device trace or frame-time A/B was available. This fixes reproducible code-level phase mismatches; it does not establish that the reported device stutter had only this cause or prove real-device smoothness.

# 0.5.1 — ProMotion120 integration (2026-11-26)

- (2026-11-29 follow-up) Default the main animation level to 3 (about 3.7x) only when its new preference is absent or invalid; preserve any valid saved numeric value, including 0. Wake and unlock defaults remain 0 with their switches off. Hook coverage and timing math are unchanged.
- Replace both legacy 120Hz paths with the supplied ProMotion120 1.0.14-1 module. The provider binary is byte-for-byte preserved (SHA-256 `ed0d0d483735bf0157cc848f5704a3925f2206c40a5ecea4f9b70b96611dddeb`).
- Keep existing `Enabled` and `HighRefresh` preferences and defaults. Both must be enabled at process startup; changing either requires restarting SpringBoard and target apps. Never dlclose active Substrate hooks.
- Deliberately union the main injection filter with the provider's full bundle coverage, including UserNotificationsUIServer and SpringBoardOutofCallUI. Per the 2026-11-26 follow-up, existing non-refresh features may also cover the added eligible processes under their original guards, switches and animation exclusions; this does not force-enable features or bypass injector policy.
- Use a deliberately nonmatching helper bundle filter so ordinary injection does not bypass the startup switches. It is not a security boundary against an external loader.
- Leave animation timing, wake/unlock, network, TCP_NODELAY, zombie cleanup and the manual kernel script implementation unchanged outside their old high-refresh helper; audio remains unbuilt and kernel actions remain manual.
- Preserve every original control/data archive entry's numeric owner/group, names, mode, timestamps, type and link target, avoiding the prior root-owner-group repackaging change. The final prebuilt DEB SHA-256 is `d9d430c5327ecdffa8e1c821e479a76571ff4cfba9ff686f9f09b9789839b375`.
- Add conflicts with standalone ProMotion/known overlapping refresh tweaks to prevent double installation of refresh hooks.
- This integration is arm64e RootHide only, matching the supplied provider. It may increase energy use/heat and does not guarantee measured 120Hz or game FPS.
- The shipped DEB is a minimal binary adaptation of the two pinned input packages, not a claimed reproducible Theos build. Source adapters support a subsequent independent Theos rebuild.
- Static review, per-file/package integrity checks, 144 code-page digests and isolated mocked loader tests pass. The arm64e test uses a normalized call in a Linux test-memory copy only; delivered PAC code is statically reviewed, and actual PAC execution is not runtime tested. No jailbroken-device install/load/refresh-rate measurement performed.

## Historical release notes

Target: iPhone 13 Pro, iOS 16.6.1, Relaxin.

Startup animation phase timing in 0.4.12:

- Restrict SpringBoard conversion to source durations from 0.12 through 1.0 seconds, matching UIKit eligibility. Preserve shorter and longer phase durations and delays. Scale eligible durations and delays with the same factor without flooring different phases to a shared 0.12-second duration.
- Preserve caller UIKit curves and spring parameters, and pass through the original SpringBoard timing function.
- Keep the configured acceleration level for eligible animations. Fixture tests cover short and long exclusions, range boundaries and curve/spring preservation.
- This preserves relative timing among eligible phases but allows short phases to finish in fewer frames at higher acceleration levels. No iPhone frame-time measurement or device validation is available.

External blacklist self-exclusion removal in 0.4.10:

- Stop reading RootHideConfig.plist and remove the fixed game exclusion from the shared app-hook policy. Once injected, all application bundles are eligible for hooks regardless of RootHide blacklist membership.
- Retain master/module switches and the separate manual animation exclusion list. Do not change the jailbreak injector or RootHide configuration.
- A system-level no-injection blacklist can still prevent the library from loading. This package cannot make in-process hooks run when the injector does not load it. Target-device validation has not been performed.

Phase timing and native folder animations in 0.4.9:

- Scale eligible UIKit startup delays with the same acceleration as duration. Scale exported SpringBoard delay by the acceleration level too, preserving the source delay at level zero. This fixes a demonstrated timing mismatch, not a measured device frame-drop diagnosis.
- Stop rewriting nested UIView animation options or replacing nested public spring calls. Keep the outer conversion's final delay/duration and preserve nested caller curves; do not force repeated begin-from-current-state options at each level.
- Exclude folder-specific central, crossfade, icon-grid and inner/outer fade settings from conversion. Use signature-checked SBFolderIconZoomAnimator and _SBInnerFolderIconZoomAnimator entry points to preserve native UIKit timing within folder animation setup. Settings tags keep later exports native without a global folder-visible flag or timer.
- Keep ordinary App transitions eligible even when launched from a folder. Keep independent 120 Hz requests and wake/unlock controls unchanged; power writes and thermal overrides remain removed.
- Test proportional delays at all 101 levels, native folder open/close settings, nested callbacks, exception cleanup and unaffected ordinary App settings. Private folder headers are available for iOS 14/17, not exact 16.6.1 device proof. Actual path coverage and visual smoothness still require target-device validation.

Remove all automatic low-power management in 0.4.8:

- Remove the Honor of Kings foreground low-power preference, preference reads, foreground hooks, power writes, callbacks, timeout and state restoration. Delete PowerPolicy.c/h and their build inputs.
- Remove the remaining legacy lock-screen ownership cleanup. Existing GamePerformance, GameRestoreLowPower and OwnsLowPower preferences are ignored; upgrading does not write or restore the current low-power mode. Choose the desired state manually in Control Center.
- Retain the removal of lock-screen low-power switching and thermal overrides. iOS still manages its own low-power and thermal behavior. The 120 Hz module only reads system low-power state to choose a display request.
- Keep all three 0..10 acceleration levels, their 0.1 steps and independent wake/unlock switches unchanged.
- Validate both settings and packaged binaries for absence of the removed power/thermal controls, private writers and frameworks. No iPhone device test has been performed.

Independent acceleration levels in 0.4.7:

- Replace the old duration-ratio setting with an acceleration level from 0 to 10 in steps of 0.1. Speed is 1 + 0.9 * level: 0 preserves original speed, 10 is 10x. Apply duration / speed consistently in UIKit and SpringBoard. Remove the additional 0.8 duration multiplier.
- Use a new AnimationAcceleration preference so old duration ratios are not silently interpreted using the reversed meaning. All three acceleration levels start at 0; the previous ratio is retained but ignored.
- Add separate, disabled-by-default wake and unlock acceleration switches and levels. They share only the master switch, Reduce Motion and animation exclusion policy, and do not depend on the main animation switch or 120 Hz option.
- Multiply the computed SBScreenWakeAnimationController wake speed once, after the system combines wake and lift-to-wake factors. Fall back to only the SBFWakeAnimationSettings wake factor if the final-speed method is unavailable. Keep underlying wake/sleep settings and the wake animation scope out of main animation scaling.
- Apply unlock timing to identified lock-screen wallpaper settings and the animated CoverSheet dismissal completion path while the lock screen is visible/locked. Convert its noninteractive spring completion to ease-out using the system spring's settling time as the baseline. Do not change authentication or finger tracking. Runtime method signatures are checked before installing these private hooks.
- Deliver preference reload notifications immediately. Do not mutate saved animation settings during a lock/unlock cycle.
- Extend Objective-C fixtures to test all 101 levels, independent switches, native zero, disabled state, callbacks, repeated evaluation and context cleanup. These are runtime fixtures on macOS, not iPhone tests. CoverSheet entry points are private and still need iOS 16.6.1 device validation.
- Retain the 0.4.6 removal of lock-screen low-power switching and thermal override modules.

Lock-screen power and thermal module removal in 0.4.6:

- Remove the screen-off low-power feature, its preference and battery-state monitoring. Locking no longer enables low-power mode through this feature.
- Remove the pocket and sunlight thermal preference rows and all SBPocketStateMonitor/SBThermalController hooks. Apple system thermal management remains active.
- Preserve the separate Honor of Kings foreground power option. Suspend its writes while locked, including game-exit restoration; resume evaluation after unlocking. Read current lock state before each decision to avoid relying on notification order.
- On upgrade, consume the old OwnsLowPower marker and make at most one cleanup write when the old feature owned an enabled mode and no suspended manual mode needs restoring. Preserve modes without that ownership marker. A failed cleanup is logged and is not retried automatically.
- Stop retrying timed-out power writes in a loop and ignore late completion callbacks. Future game or preference events can evaluate the game policy again.
- Keep animation formulas and 120 Hz requests unchanged. This removes a confirmed power-mode interference path; the reported inverse ratio and lock/unlock animation-speed symptoms have not been validated on an iPhone.
- Add regression checks for locked-state no-op, legacy/manual power decisions and absence of removed thermal/power hooks in both packages.

Animation application fixes in 0.4.5:

- Fix a concrete no-op: the iOS 16 BSAnimationSettings factory returns an immutable object without setSpeed:. The old code silently skipped the speed write; its double setter cast also did not match the mutable class float setter. Pass the scaled duration into the immutable factory instead.
- Install ordinary UIView animation hooks in SpringBoard as well as apps. Add duration-based UIViewPropertyAnimator initializers and the running factory, using non-spring ease-out timing and a shared nesting guard against double scaling. Preserve callbacks, delays and animator identity/lifecycle.
- Explicitly include com.apple.springboard in the injection filter alongside UIKit. This is a coverage precaution, not evidence that the old filter failed on the device.
- Keep the 0.4.4 speed multiplier, user settings and 120 Hz behavior. No global fluid-response or Core Animation speed hook is introduced.
- Add runtime regression tests that install the production Logos hook source on Objective-C fixtures, reproduce the immutable-object no-op, and verify forwarded values, nested scaling, callbacks, exclusions, disabled state and Reduce Motion. These are macOS fixtures, not iOS device tests.
- The missing property-animator hooks and immutable settings write are confirmed code defects. Their contribution to the reported device symptom remains unmeasured; jailbreak injection, other tweaks and private fluid transitions still require device evidence.

Faster ease-out transitions in 0.4.4:

- Reduce controlled UIKit animation durations by 20% at the same user factor (0.30 s becomes 0.24 s at factor 1.00). Apply the equivalent playback-speed change to the existing SpringBoard conversion, subject to its existing 0.1..10 speed bounds.
- Keep the non-spring ease-out curve and BeginFromCurrentState behavior. Transition geometry, opacity targets, delays, and 120 Hz configuration are unchanged.
- Keep the saved/default animation factor (default 1.00, range 0..10, step 0.01). At factor 1.25, duration scaling matches factor 1.00 in 0.4.3 for the controlled paths. Existing factor-zero semantics are unchanged.
- Cache the current process animation exclusion when settings load/reload instead of reading preferences and scanning the list on every animation call. Settings notifications refresh this cache.
- UIKit scaling remains limited to the existing 0.12..1.0 second input range. No new private transition hooks are added.
- No iPhone frame-time measurements or device animation tests have been performed; faster scheduling does not establish higher FPS or smoother rendering.

Ease-out animation timing in 0.4.3:

- Preserve transition geometry and opacity targets. Use the system ease-out curve for a responsive start and gradual deceleration at the end, without adding a crossfade.
- Apply the curve to the existing SpringBoard non-spring settings conversion and UIKit duration APIs, including the two convenience overloads.
- Keep animation-factor scaling and the independent 120 Hz configuration unchanged. No PerformanceTweak binary or hooks are included.
- Respect the animation switch, Reduce Motion and the current process animation exclusion for duration/options as well as spring conversion. Preserve nested spring conversion state.
- Does not cover every private transition, interactive gesture animator or animation API. Device appearance, folder opening and interrupted transitions still require iOS 16.6.1 testing.

Optional TCP small-packet latency setting in 0.4.2:

- Add TCPNoDelay, off by default and gated by the master switch. Set TCP_NODELAY once on new IPv4/IPv6 TCP sockets created through the hooked socket symbol in injected app processes.
- Preserve socket results and errno, ignore option failures, and allow subsequent app setsockopt calls to override the initial choice. No connection retries or traffic capture.
- Exclude SpringBoard and non-app processes from this hook. UDP/QUIC, system networking services and paths bypassing socket are not covered.
- Existing sockets retain their options; fully quit and reopen the app after changing the switch for a clean comparison.
- Disabling Nagle can help small TCP writes but can increase packet overhead and battery use. It does not boost radio signal, remove carrier limits or guarantee download/game improvements. No global priority override is installed.
- Tests exercise real local TCP sockets on Linux and macOS; no iPhone latency, throughput or battery measurements have been performed.

Non-spring UIKit timing update in 0.4.1:

- Apply the explicit ease-in-out curve when converting UIView spring API calls to non-spring animations; retain existing duration, delay, and non-curve options.
- Leave the animation speed multiplier and all 120 Hz behavior unchanged.
- This changes timing only; it does not provide alpha fade for SpringBoard app launch or app switching.
- No device animation validation has been performed.

Animation exclusion action fix in 0.4.0:

- Bind the Settings row through the Preferences `action` selector instead of `detail`, so tapping it invokes the in-place list editor rather than attempting controller navigation.
- Keep fade-style SpringBoard launch/app-switch transitions out of this change; iOS 16.6.1 private transition targets have not been verified, and changing SBFAnimationSettings does not alter view alpha.
- No device Settings or animation validation has been performed.

Animation exclusion settings crash fix in 0.3.9:

- Replace navigation to an unsupported custom Preferences child controller with an in-place action sheet flow on the existing PSListController.
- Keep adding and removing Bundle IDs in the animation-only exclusion preference.
- No device Settings launch or exclusion-list UI validation has been performed.

Animation exclusion list and audio module removal in 0.3.8:

- Add a Settings list for app Bundle IDs whose UIKit and SpringBoard animation adjustments should be skipped; edits apply through the existing preferences notification.
- Do not consult the Relaxin blacklist for animation decisions. The local exclusion list affects animation hooks only.
- Remove the experimental audio tweak from the package and its Settings switch; retain source files outside the build target.
- No device UI, launch, app-switching, audio-removal, or stability validation has been performed.

SpringBoard animation loading fix in 0.3.7:

- Fix the main tweak's process gate: SpringBoard is not an `.app` bundle, so the previous app-only check returned before installing any SpringBoard animation hooks.
- Load the main animation tweak in SpringBoard and application bundles; do not apply the Relaxin app blacklist to this main tweak as requested.
- Leave the independent refresh-rate and audio tweak loading gates unchanged.
- This enables the existing SpringBoard speed and non-spring animation settings hook; it does not convert launch or app-switch visuals into a fade transition.
- No device launch, app-switching, fade, folder, or stability validation has been performed.

SpringBoard speed-only smoothing update in 0.3.6:

- Apply the animation multiplier to SpringBoard playback speed only; keep the native duration and ease-in-out non-spring timing unchanged to avoid double scaling on app launch and app switching.
- Bound playback speed to 0.1x through 10x; 1.00x preserves the source speed and 0.00x uses the capped maximum speed.
- Leave all 120 Hz behavior unchanged.
- No device launch, app-switching, folder, or playback-speed validation has been performed.

Smooth non-spring transition update in 0.3.5:

- Use an explicit ease-in-out curve for option-based app and SpringBoard transitions, preserving existing non-curve options and continuing interrupted animations from their current state.
- Keep the 120 Hz request independent from animation conversion and duration scaling.
- No device animation, folder, or launch-transition validation has been performed.

Independent 120 Hz and transition continuity update in 0.3.4:

- Decouple 120 Hz from the master switch, animation toggle and animation duration multiplier; only the 120 Hz preference and low-power mode affect it.
- Apply the 120 Hz frame-range request to original animations even when animation conversion is disabled.
- Preserve the original SBFAnimationSettings speed when creating non-spring ease-in-out transitions.
- Keep BeginFromCurrentState for option-based UIView transitions and original delay/duration values for smoother interruption and handoff.
- No device 120 Hz or transition-continuity validation has been performed.

Global 120 Hz animation update in 0.3.3:

- Enable the 120 Hz preference by default.
- Request CAFrameRateRange 120/120/120 and a high-frame-rate reason for SBFAnimationSettings-based transitions, including app launch/loading and folder transitions.
- Keep non-spring ease-in-out timing for those transitions.
- Remove thermal-state gating from the 120 Hz preference as requested; low-power mode can still cap refresh.
- This increases heat and battery use during sustained animation and is not a thermal-safe configuration.
- No device 120 Hz or loading-animation validation has been performed.

Low-power write and animation overhead hardening in 0.3.2:

- Add a three-second timeout and serial guard to low-power mode writes so a missing completion callback cannot leave power-mode changes permanently blocked.
- Retry power policy evaluation after a timed-out write, including unlock/charging restoration.
- Cache the BSAnimationSettings factory class, selector and ease-in-out timing function instead of resolving them for every transition.
- These changes reduce the chance of a stuck low-power/downclock state and lower SpringBoard animation conversion overhead.
- No device power, thermal or frequency validation has been performed.

Thermal throttling mitigation in 0.3.1:

- Stop forcing SBThermalController isInSunlight to YES; the "锁定阳光暴晒" switch now only suppresses SpringBoard thermal level/blocked responses and leaves the real sunlight state visible to other system components.
- Remove the global SBFFluidBehaviorSettings conversion that replaced every fluid interaction with a fixed 0.3-second animation, reducing continuous animation load and heat.
- Keep the duration-based non-spring conversion for SBFAnimationSettings transitions.
- Make the 120 Hz preference yield to Serious/Critical thermal state and react to thermal-state changes.
- These changes target automatic throttling caused by forced sunlight state, excessive fluid animation and 120 Hz heat.
- No device thermal or frequency validation has been performed.

Global non-spring transition update in 0.3.0:

- Convert UIView spring animations to ease-in-out non-spring transitions in apps and SpringBoard.
- Export SpringBoard SBFAnimationSettings and SBFFluidBehaviorSettings as duration-based BSAnimationSettings with ease-in-out timing, removing spring bounce globally.
- Default the animation duration multiplier to 1.00; changing it scales the non-spring transition duration.
- Keep BeginFromCurrentState for option-based UIView transitions so interrupted animations continue from the visible state.
- Add a top-right "注销" button in Settings; it posts a Darwin notification and lets SpringBoard restart itself.
- Turning off "调整动画" restores native spring behavior.
- No device animation, folder or respring validation has been performed.

0.2.0-based non-spring transition update in 0.2.5:

- Use the 0.2.0 feature set as the base, retaining the thermal toggles and battery-related switches.
- Convert app-level UIView spring animations to non-spring ease-in-out transitions with no bounce.
- Apply BeginFromCurrentState to option-based UIView transitions so interrupted animations continue from the current visible state.
- Keep SpringBoard folder and app-launch transitions native; no global SpringBoard spring settings are modified.
- Keep zombie reaping disabled by default because it can interfere with SpringBoard child handling.
- No device animation or folder validation has been performed.

Non-spring smooth animation update in 0.2.4:

- Leave UIView spring animations untouched so system spring curves remain native.
- Accelerate only non-spring UIView duration animations.
- Use an ease-in-out curve and BeginFromCurrentState for option-based UIView animations so interrupted transitions continue smoothly.
- SpringBoard folder and app-launch transitions remain stock; no global SpringBoard spring settings are modified.
- No device animation smoothness or dropped-frame measurement has been performed.

Folder transition stability rollback in 0.2.3:

- Remove the global SpringBoard SBFAnimationSettings speed hook and SBFFluidBehaviorSettings response hook so folder open/close transitions use stock timing.
- Revert the 0.2.1 120 Hz duration alignment and BeginFromCurrentState changes; app animation scaling returns to the 0.1.7 duration behavior.
- Keep app-launch and system folder spring animations native; app-internal UIView animations remain adjustable.
- Change zombie reaping to disabled by default; it remains an opt-in switch under 网络与电池.
- If folder opening still fails, disable the two thermal switches and the zombie reaping switch, then restart SpringBoard.
- No device folder or animation validation has been performed.

Spring speed regression fix in 0.2.2:

- Fix SBFAnimationSettings speed direction: multiplier values below 1 now increase spring speed instead of slowing it down.
- Values above 1 slow spring playback proportionally; 0 is capped at 10x speed to avoid a stalled folder transition.
- This restores folder and app-launch spring responsiveness; 0.2.1 frame alignment and interruption handling remain.
- If stutter persists, turn off the thermal toggles and zombie reaping before testing again.

Animation smoothness update in 0.2.1:

- Frame-align accelerated UIView animation durations to 120 Hz on ProMotion devices, with a 60 Hz fallback.
- Keep the requested animation multiplier while avoiding fractional display-frame durations.
- Add BeginFromCurrentState to option-based UIView animations so interrupted transitions continue from the visible state.
- Spring behavior keeps its shape; only playback speed changes.
- No device animation smoothness or dropped-frame measurement has been performed.

Thermal state toggles in 0.2.0:

- Add a disabled-by-default "禁用口袋高温" switch: SBPocketStateMonitor reports out-of-pocket and forwards pocket updates as out-of-pocket.
- Add a disabled-by-default "锁定阳光暴晒" switch: SBThermalController reports isInSunlight as YES while SpringBoard thermal level and blocked state are reported as nominal, avoiding SpringBoard-side throttling from the forced sunlight state.
- This does not disable kernel, hardware, thermalmonitord or per-app thermal protection.
- Forcing sunlight state is an explicit override and is not a cooling or battery optimization.
- No device thermal, frequency or stability validation has been performed.

Zombie reaping update in 0.1.9:

- Add an enabled-by-default option to reap SpringBoard zombie child processes every five seconds.
- Reaps only terminated children of the SpringBoard process with WNOHANG, preventing PID exhaustion without touching running processes.
- Add a "自动清理僵尸进程" switch under 网络与电池; disabling it cancels the timer.
- No device PID-count or stability measurement has been performed; reaping consumes exit statuses SpringBoard has not read itself.

App launch animation update in 0.1.8:

- Apply the animation duration multiplier to SpringBoard's SBFAnimationSettings speed, which covers the app-open icon zoom and home screen spring animations.
- Keep the spring curve shape unchanged; only playback speed scales.
- Honor the existing animation switch, Reduce Motion and 0.00-10.00 multiplier behavior.
- No device launch-latency or animation measurement has been performed.

Relaxin blacklist integration in 0.1.7:

- Read RootHideConfig.plist through jbroot in RootHide packages before installing plugin hooks.
- Exclude app identifiers whose appconfig values are true; preserve the fixed Honor of Kings exclusion.
- Use the shared entry policy for the main, audio and SpringBoard refresh modules.
- Keep the blacklist read-only. Standard rootless packages retain only the fixed game exclusion.
- Missing, unreadable or malformed configuration does not activate the extra exclusions.
- Changes require fully quitting and reopening the affected app.
- RootHide itself controls pre-launch injection. This additional check cannot unload dylibs or guarantee anti-cheat compatibility.
- Add Foundation-based tests for exclusion matching, plist booleans and malformed data.
- Device configuration access, injection behavior and game compatibility remain untested.

Game exclusion update in 0.1.6:

- Exclude Honor of Kings (`com.tencent.smoba`) from the main and audio plugin initialization.
- Do not install animation, network or audio hooks, or register plugin observers in the game process.
- Preserve foreground-game low-power management in SpringBoard and the SpringBoard-only 120 Hz option.
- Fully quit and reopen the game after upgrading to remove hooks from the old process.
- This does not modify the Relaxin/RootHide blacklist or prevent the injector from loading the dylibs.
- No device or anti-cheat compatibility validation has been performed.

Game and display policy update in 0.1.5:

- Add an enabled-by-default low-power exemption for foreground Honor of Kings (`com.tencent.smoba`).
- Restore a suspended manual low-power state on leaving the game, locking, or disabling protection.
- Use `_PMLowPowerMode` on iOS 15+ with completion confirmation and a legacy fallback.
- Add an optional SpringBoard-only 120 Hz display-link preference, disabled by default.
- Restore original frame requests when disabled or in low-power mode.
- Do not withdraw the 120 Hz request based on thermal state; system thermal protections remain in control.
- This is not a CPU/GPU frequency lock or guaranteed 120 FPS; game render loops are unchanged.
- Package the supplied six sysctl values as a manual root-only apply/restore module.
- Skip unsupported keys, retain original values, and attempt rollback on a failed write.
- Do not run kernel writes at installation, startup, or game entry; the 24-hour pressure delay remains experimental.
- No device FPS, thermal, battery, or private-interface validation has been performed.

Battery overhead update in 0.1.4:

- Install audio hooks and route monitoring only after the EQ is enabled.
- Do not wrap new audio callbacks while the EQ or master switch is off.
- Run power-mode checks only in SpringBoard when preferences change.
- Keep ownership-aware lock-screen low-power mode and unlock/charging restoration.
- Enabling EQ for an already-playing app may require restarting that app.
- No device battery-life improvement has been measured.

Display name update in 0.1.3:

- Rename the package and Settings interface to cc优化系统.
- Preserve the package identifier and preference domain for in-place upgrades.

Settings icon and animation precision update in 0.1.2:

- Use the supplied cat silhouette with a transparent background, without the outer circle.
- Include standard, 2x and 3x Settings icons.
- Adjust animation multiplier in 0.01 steps and display two decimal places.

Includes the fixes for the missing Settings entry in 0.1.0:

- Add `isController = true` to the PreferenceLoader entry, matching the Theos preference-bundle template.
- Add the preference domain to each switch definition.
- Validate controller metadata, switch definitions and installed bundle paths in both packages.
- After upgrading, reload SpringBoard and fully reopen Settings.

- Animation toggle and duration multiplier 0.00 through 10.00 in 0.01 steps; default 0.90.
- Screen-off low-power mode with ownership-aware restoration.
- Waiting for connectivity on new default/ephemeral URLSession configurations.
- Experimental RemoteIO playback EQ, disabled by default.

Packages:
- `iphoneos-arm64.deb`: standard rootless, under `/var/jb`.
- `iphoneos-arm64e.deb`: RootHide package scheme, for the Relaxin environment.

Rootless and RootHide packages are alternatives. Install only the format supported by your package manager.

Compilation and automated core checks do not establish device compatibility. No phone testing, latency reduction, battery-life improvement, or all-app audio coverage has been established. EQ does not cover AVPlayer/AudioQueue/system audio paths and is not Dolby.
