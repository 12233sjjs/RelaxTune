# 0.5.20 TEST：三项有界运行时减负

基线为已独立通过静态成品与官方CI绑定的0.5.19 `8e1c6f05d108497f946fa7aff0090c9fbc613116`。用户明确选择三项全部完成后上传并打包；只在新测试分支，禁止main/tag/Release/装机。

## 一、FCU进程准入

原代码两种手动模式都让普通App原速，但仍安装6个动画方法hook、关联属性、读取FCU偏好并订阅两条Darwin通知。新代码只在原UI进程和hostBundleID分类之后加早返回：非SpringBoard/非原WidgetRenderer前缀不初始化。扩展仍依原宿主bundle优先、无宿主时回退扩展ID；不把所有`.appex`一律排除。

原允许的桌面/Widget仍安装FCU、缓存严重/临界温度并热切换手动模式；动画算式、原setter、repeat/finally/过期记录与滚动豁免逐字不改。保存的白/黑名单不清除，但普通App两档原速的既有语义不变。过滤器未变，不能声称动态库不再注入/映射。

## 二、桌面淡化按需安装

SpringBoard且Enabled和ReduceHomeScreenFade为真才请求安装；scale/crossfade独立CAS，合法类/签名确认后才占安装标记，后续请求可以补装先前缺失的类。原设置通知在真实RTLoadSettings后请求安装，冷启动仍由原主ctor调用。不新增observer或轮询。

关闭后不卸载，所有实时开关、ABI、动态图标类、锁状态getter、Reduce Motion和异常检查保留；不能把安装时检查替代每次安全校验。重复通知不重复安装。默认实验开关仍关。Substrate/内部Logos没有通用成功返回保证，CAS不等同真实系统patch成功。

## 三、去重启动设置读取

**采用更小的方案：只删除Network.x重复ctor。** Tweak原ctor本就重读设置、注册现有通知后调用socket installer；该installer的App/SB/主开关/TCP/CAS检查逐字保留。Refresh、Settings.m/h不改，主库普通App完整启动读取从3轮变2轮；没有`dispatch_once`缓存，也没有合并设置通知，不扩展原主ctor注册前读取窗口。

这种计数仅指主RelaxTune模块，FCU普通App零初始化是另外一项。高刷供体加载/保活不变，其内部开销不计在这两轮内。删除独立网络ctor可能调整其相对于其他动态库构造器的早期安装时点，不能宣称所有第三方hook链已经验证。符号缺失后由后续设置通知重试，不承诺自动周期重试。

## 验证与回退

固定 .19 七份原源和独立SHA：四份精确变换，Settings.m/h/Refresh原字节。先严格验证.20，再投影到原.19/.18/.17历史门禁，历史供体manifest不回填新哈希。FCU源码provenance两副本仅版本和FCU源SHA更新。

- FCU：实际Logos ctor+Foundation平台桩，普通App/扩展/宿主/边界ID、桌面/Widget两档与热通知；原生定向变异须先编译后命中特定断言。
- 淡化：默认关/总关/非桌面不安装、运行中开启、分别缺类/坏签名后重试、关后原实现、重复安装；原有实时安全负控保留。
- 启动：实际Settings/Tweak/Network/Refresh生成源码，固定.19三ctor六排列对照新两ctor两排列；设置矩阵、ctor间设置变化、通知始终重读、供体原加载条件；不复制生产算法。
- Linux只跑C与源码/Logos生成，macOS实际编译执行由CI记录；最终交付还需官方ZIP身份、实际DEB与独立compiled、payload/元数据、Mach-O代码页和独立包审。

以上不是iOS真机AMFI/PAC/dyld、网络/跨插件安全、FPS/120Hz、MB/CPU/功耗实测。不要由减少hook数或读设置次数推导量化收益。升级后重载SpringBoard并完全退出重开设置/App，异常可降级已验收0.5.19，未迁移/删除偏好。
