# 0.5.23 TEST：移除内置120Hz模块

基线：已独立验收的0.5.20提交 `5b7f7bedad28578b087c9088dfe6ec6cce409712`。本版本不实现自适应帧率替代，也不更改温控；彻底停止本插件提供的120Hz模块。

- 从生产包删除 `RelaxTuneProMotion120.dylib` 与专用Filter，并移除 `Refresh.x`、Theos主库源列表、自动加载回调和 `RTRefreshRateDidChange`接口。
- 删除当前设置页刷新率组与`HighRefresh`开关，以及运行时`RTHighRefresh`字段/读取。既有用户域中的`HighRefresh`历史值**不读取、不清除、不迁移、不写回**，仅处于休眠状态；重新装回旧版时旧值仍在。
- 清除手动模式和当前说明中的“保留高刷”陈旧表述；包Description不承诺强制高刷，移除仅用于防止重复高刷Hook的五项Conflicts。独立FakeClockUp的三项Conflicts保留。
- RelaxTune主Filter、Enabled、FCU、手动正常/省电模式、滚动保护、网络、桌面淡化、温度观察和ZombieReap策略均不属于本次移除，不扩大更改。
- 0.5.20旧供体二进制只留在冻结测试输入/历史归档，不能进入生产layout或新DEB。固定源哈希与“包内无 provider/filter/loader”负控共同防止只隐藏开关却仍带入/加载供体。
- 高刷设置项不再出现并不意味着硬件屏幕不支持ProMotion；系统、其他插件、游戏或设备硬件仍可能自行选择刷新率。本包不再请求、提供或强制120Hz。

## 验证和限制

除全量回归、实际RootHide构建外，原生Fixtures需继续验证FCU手动模式/温控/滚动、通知网络行为及动画Hook仍可工作；包级递归检查所有路径没有provider/filter副本，主动态库不含高刷供体加载token，FakeClockUp主模块与设置二进制仍等于本次编译产品。偏好测试要明确检测旧`HighRefresh=true/false`不会被改写，而不是要求旧key被删除。

静态源码、macOS受控原生夹具和包检验不等于越狱设备温度/帧率/耗电/续航验收；移除供体可能降低其驻留负载，但实际发热原因和减少量未测。安装后重载SpringBoard并重启目标App；回退用已验收0.5.20测试包。
