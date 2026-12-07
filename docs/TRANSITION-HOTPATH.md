# 0.5.18 TEST：桌面转场热路径有限减负

## 范围与依据

基线 a26cbebbb27330dbb8840e92dfb42dcbc865eb15（0.5.17）。用户反馈桌面与App切换、App动画/滚动卡顿，关闭FCU后仍卡，发热/低电量时更明显。此反馈不能确定唯一根因。用户最终选择“尝试转场减负”，保留高刷供体，不以此版本宣称修复滚动。

唯一生产代码差异是 `src/VisualDimming.x`：

1. 固定的 `NSSelectorFromString` 改为编译期 `@selector`；
2. 锁状态 NSString/NSArray literal遍历改为栈上固定SEL数组，顺序仍为 `isUILocked`、`isLockScreenVisible`、`isUIUnlocking`。

不缓存Class、manager、IMP、方法签名/ABI判断或锁状态。每次仍检查animator的`fadesHomeScreen`、`targetIcon`签名和应用图标；每次获取manager、检查签名及读取实时锁状态。保留exact animator class、功能/排除项/Reduce Motion、异常回退和原方法调用。它只减少有限的桥接/临时容器工作，未测CPU耗时或分配总量。

## 使用与不变项

- **设置 → cc优化系统 → 减少桌面淡化（实验）仍默认关闭**，不自动更改已保存值。关闭时没有本次有效路径减负收益；开启时才进入受保护的路径。
- 不改变动画时长、弹簧参数、转场渲染、120Hz请求或实际面板调度。
- `Refresh.x`、原ProMotion120 1.0.15-1二进制/过滤器/保活、FCU源、滚动时序豁免、中文面板和全部设置默认值保留；旧 `Animation.x` 不编译。
- 两档手动模式继续 .17 规则。保留系统温控；不修改低电量开关或伪装温度；不新增后台轮询/清理。
- 安装后重载SpringBoard，完全退出再重开设置和App。仅RootHide/arm64e，沿用iOS16/Relaxin环境，不适用于标准rootless。

## 验证边界

固定旧源码SHA256 `74e9273085c2f6a7d3ba4ab5f28321c8641ff80b843bd86d17c4277eb663ff4d`。精确变换守卫拒绝任何额外生产修改；原生夹具以实际Logos生成当前与旧源码，比较返回行为、短路与操作计数，并运行编译成功的定向错误变体。完整结果以本次CI artifact REPORT与DELIVERY为准；未完成阶段不得标记通过。

这些是macOS Foundation/私有类mock，不是iOS SpringBoard/UIKit行为证明。方法转换调用次数下降，不等于真实帧时、刷新率、续航或温度改善。没有真机签名信任、安装或120Hz验收；不承诺修复热降频、系统LPM、其它插件冲突或App滚动卡顿。

## 设备A/B与回退

1. 先在冷机、系统低电量关闭时，对同一App开合/多任务切换重复相同操作，.17与.18保持同样FCU模式/倍率和实验淡化开关，避免同时改多个变量。
2. 分别记录实验淡化开启/关闭；只比较同状态版本间的差异，不能把不同视觉效果当作帧率改进。不要为了测试而开启五秒ZombieReap。
3. 若更卡、图标淡化异常或崩溃，先关闭实验淡化并重载；必要时用可信 .17 覆盖回退。不要为追求120Hz关闭温控或在发热时继续施压。

仅新增测试分支与Actions，不改main、不创建tag/Release、不自动装机。用户私人视频/分析不上传仓库。
