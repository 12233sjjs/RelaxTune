# 0.5.15 TEST：平衡省电（保留高刷）

> 历史版本策略。0.5.22起内置120Hz供体及HighRefresh活动开关已移除；下文仅描述0.5.15/0.5.16当时行为，不能视为当前功能承诺。

> 历史设计，仅描述 0.5.15 / 0.5.16。0.5.17 已改为手动正常/省电二选一，
> 不再按系统低电量状态改变 FCU 准入，当前行为见 [手动双模式说明](POWER-MODES.md)。

## 范围与开关

以已交付 0.5.14 TEST 为基线；`BalancedPower` 属于
`com.12233sjjs.relaxtune`，缺省为开启。开关位于设置 → cc优化系统。
这是限定的实验性调度优化，不是系统低电量模式，也不是续航保证。

| 模块/状态 | 平衡省电开启 | 平衡省电关闭 |
|---|---|---|
| ProMotion120 | 原 `Enabled && HighRefresh` 启动策略，原供体及保活保留 | 完全相同 |
| 普通 App / App Extension FCU | 原始参数透传，不应用加速 | 原 FCU 启用/名单策略 |
| SpringBoard/WidgetRenderer FCU | 原独立开关/禁用桌面规则；正常状态可加速 | 原规则，不额外按电源/温度限制 |
| 桌面 LPM 或 serious/critical 温度 | 暂停新的 FCU 调速；恢复正常状态后可恢复 | 原 FCU 行为 |
| SpringBoard 僵尸回收 | 不创建、取消原可选五秒 timer | 原 `Enabled && ZombieReap` 策略 |
| 网络、桌面淡化、手动内核面板 | 本轮实现不改 | 本轮实现不改 |

`WidgetRenderer` 的识别沿用 .14 原逻辑。应用打开/返回桌面等可见过渡不全
由一个进程产生，不能保证每种过渡都加速。既有动画不会被追溯改写；
低电量/温度变化影响后续 setter 的准入。滚动属性的精确豁免仍保留：
`bounds`、`bounds.origin`、`bounds.origin.x`、`bounds.origin.y`；不改惯性、
到边回弹或下拉刷新，非所有滚动场景都覆盖，参见原滚动说明。

原偏好不写入、不重置、不迁移。关闭平衡省电后先前 FCU 名单/倍率和
ZombieReap 值仍可恢复作用。cc 的功能开关依然不控制独立 FCU。

## 为什么不能承诺明显省电

- 僵尸回收原本默认关闭；若未启用，不能把暂停它算作新增的五秒唤醒收益。
- 高刷供体保持字节不变。其桌面 display-link 保活和恢复工作没有被此开关
  关闭。强制高刷可能保留额外能耗；不能同时宣称已消除全部高刷保活。
- 应用动画不再加速是时序策略，不等于减少固定数量的 GPU 工作或节省百分比。
- 新增两个桌面状态观察者也有开销。没有真机测量，净收益可能有限或不明显。
- 不伪造 `isLowPowerModeEnabled` / `thermalState`，不关闭系统低电量模式或
  温控，不增加清内存 daemon，不杀后台，不按供体内部偏移控制私有状态或卸载。
- “保留强制高刷”指保留插件现有请求和启动控制；系统限制、设备能力、游戏
  策略及温控仍可能影响实际面板 Hz/FPS，不能保证低电量下实际120Hz。

## 事件驱动实现

仅 SpringBoard/WidgetRenderer 注册 Foundation 电源和温度通知。按 Foundation
要求先读取 thermalState 再注册温度通知，订阅后完整快照一次关闭启动空隙；
通知回调用 NSLock 串行快照并写原子缓存，五个 FCU setter 只读缓存。
在状态切换或滚动豁免导致新的原速时长写入时，清理同一动画上过期的加速时长
记录，避免后续循环恢复覆盖新值；仍保留 eligible spring 的 superclass 转发及
线程局部 finally 恢复，不能直接跳过所有循环恢复。
没有新增 timer、dispatch_after 或每帧 OS 状态查询。普通 App 不订阅这些状态。
观察者保留到进程结束，无运行时供体热卸载；原设置 Darwin 通知仍用于读偏好。

Apple 官方接口依据：
- [电源状态通知：收到后查询当前低电量状态](https://developer.apple.com/documentation/foundation/nsprocessinfopowerstatedidchangenotification)
- [温度状态变化通知](https://developer.apple.com/documentation/foundation/processinfo/thermalstatedidchangenotification)
- [减少定时器使用](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/EnergyGuide-iOS/MinimizeTimerUse.html)

这些文档不证明其他越狱插件不会改变系统 getter；完整 tweak stack 要真机验证。
本供体的私有刷新限制 hook 也不能等同于已证实伪造公共 LPM getter。

## 验收和可回退对照

1. 安装后重载 SpringBoard，完全退出重开设置与目标 App；高刷开关仍须重载。
2. 保持相同亮度/网络/电量区间/温度/充电状态，先记录原 FCU 名单和开关。
3. 平衡省电 ON：测试微信等应用内部原速；桌面、文件夹、多任务按原 FCU 设置。
4. 打开系统低电量模式：新桌面动画调速应暂停，关闭后恢复；无需改高刷开关。
   严重温度只用真实设备状态观察，**不要人为加热设备或关闭温控**。
5. 关闭平衡省电：核对原名单/倍率重新生效，保留高刷表现；注意这不是卸载。
6. 若原来启用 ZombieReap，再比较 ON/OFF 的可选轮询。默认未启用者不必启用它。
7. 续航比较应多轮、同负载、同持续时长，记录温度与实际帧率；单次电量变化或
   动画更快不算功耗证据。先确认无崩溃、无微信回摆回归，再考虑长期对照。
8. 可关闭新开关回原策略；必要时安装可信 .14 包降级。无自动设备安装。

测试门禁包括实际 Logos 源码 mock、偏好读取、timer 生命周期、固定旧源和
定向先编译再失败负控，以及实际 DEB 对编译产物、原供体及源码范围检查。
macOS Foundation mock 不是 iOS/UIKit/RootHide/dyld/PAC/AMFI、实际电源/温度
通知交付、面板刷新率或续航验证。最终通过情况以具体 CI 和交付记录为准。
