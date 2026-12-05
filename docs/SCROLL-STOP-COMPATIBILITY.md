# 0.5.14 TEST · 停滚回摆兼容候选

基线为 0.5.12（`02c13f9f3b192a9b8618d1b765f83f654ac76874`），不含 MemTrim、安装 helper、maintainer 脚本或新 daemon。只在新分支构建，不改 main、不发布 Release。

## 用户要求与证据

用户录屏为微信朋友圈列表中途滑动，明确要求“去掉回弹，保留正常惯性”；用户实际 A/B 回答：关闭 FakeClockUp、完全退出重开微信后停止回摆消失。这支持测试 FCU 兼容策略，不证明某一 UIKit 内部路径。

## 候选机制

固定 FakeClockUp 上游源码 `753f09310664a55b018b44459f3ee56beacacd81`。重建引擎仍使用原进程筛选、白/黑名单和同一中文面板；保留原版 spring/时长加速及重复动画恢复行为。

新增公开 Core Animation keyPath 精确匹配 `bounds`、`bounds.origin`、`bounds.origin.x`、`bounds.origin.y`：在既有 spring 的 damping/stiffness/velocity/duration、普通 CAAnimation duration setter 内，命中时原值传递，不做倍率变换；在赋入新原生 duration 时清除可能遗留的循环恢复记录。重复动画恢复期间 TLS 标记改为 finally 安全恢复。

原始供体引擎仍以固定字节存于源码 layout，仅作保留输入；Theos 将本次 `src/FakeClockUpCompatibility.x` 构建结果安装到同一 `FakeClockUp.dylib`，CI 必须证实实际包逐字等于唯一编译产物且不同于原始 donor。不得把衍生引擎称为原版二进制不变。原中文面板、高刷供体、其他生产源码及设置项原样。

## 不修改

- `UIScrollView.bounces` / `alwaysBounce*` / `decelerationRate`；
- contentOffset、手势速度、滚动代理、列表目标位置；
- layer speed/timeOffset 或所有 spring 的阻尼比；
- `src/Animation.x` 仍不编译；
- FakeClockUp 用户保存的名单和倍率；
- 高刷、网络、桌面淡化、手动内核功能。

## 测试候选的局限

- 这是 **bounds 属性计时豁免，不是对 UIScrollView 所有权或“刚好停滚”的识别**。普通视图的整个 bounds 大小动画也可能恢复原速；不是全局弹簧关闭。
- keyPath 需要在 setter 调用时已知。先设参数后设 keyPath 的已改值不会倒推还原。
- CAAnimationGroup 外层时长、display-link/独立 UIAnimation/异步数值滚动不在本次覆盖内。
- 原 FCU damping/f、stiffness/f² 数学上保留阻尼比；不得据此直接说它一定创建了新弹簧。
- 静态页摘要、macOS mock 与变异对照不替代 iOS dyld/AMFI/PAC、微信真实生命周期或流畅度实测。

## 真机验收

安装后重载 SpringBoard、完全退出重开微信，同一名单/倍率/列表中部做原版开启、关闭、本 TEST 开启三方对照。检查轻甩/快速滑动/减速中按停/反向拖动：不再出现额外反向回摆，惯性仍正常；再确认下拉刷新、到边原生回弹、键盘和导航动画正常。若无效，不扩大为全局禁弹簧，改用短时诊断构建收集类/keyPath/调用顺序。
