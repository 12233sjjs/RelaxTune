# 0.5.19 TEST：按需安装可选网络 hook

## 授权与范围

基于 0.5.18 `15d7d06b7dd8d81da7a9b57d738def72c7d60c5d`，只改 `src/Tweak.x`、`src/Network.x` 和 `src/Settings.h` 两条函数声明。新分支 `codex/relaxtune-lazy-network-hooks-20261207`；不合并 main、不 tag/Release、不自动安装。本版没有实施风险更高的 FCU 按 App 延迟安装或缩小注入过滤范围。

## 安装语义

| 总开关 | Network | TCPNoDelay | 从未安装过时 URLSession/socket |
|---|---|---|---|
| 关 | 任意 | 任意 | 均不安装 |
| 开 | 关 | 关 | 均不安装 |
| 开 | 开 | 关 | URLSession 两个类方法安装一次 / socket 不装 |
| 开 | 关 | 开 | URLSession 不装 / socket 安装一次 |
| 开 | 开 | 开 | 各自安装一次 |

默认 Enabled=true、Network=true、TCPNoDelay=false，保持原值。所以默认只省略未开启的 socket hook；不声称默认 URLSession hook 也被移除。

- 仅原本符合资格的 App 进程；两处 installer 都保留 App 检查和 SpringBoard 排除。
- 现有 Darwin 设置通知仍投递到主队列，先 `RTLoadSettings()`，再请求两种安装。不新增通知观察者或轮询。两个旧构造器仍保留，不假定其链接顺序。
- 原子 compare-exchange 防止构造器/重复设置通知重复安装。找不到 socket 符号时撤销安装标记，后续通知可重试。Substrate API 无成功返回值，原生 mock 不能证明实际 iOS patch/跨插件 hook 链。
- 安装后关闭不卸载 hook，replacement 继续按实时原子偏好决定是否应用策略。这样避免对已建立的 hook 链做不安全恢复；想比较完全未安装基线必须彻底退出重开进程。
- 对已有 URLSession 配置/会话或既有 socket 不追溯修改；新创建对象沿原策略工作。不开启 TCP 不影响 Network，反之亦然。

## 保留功能

高刷供体、过滤器、`Refresh.x`、保活、FCU 手动模式/滚动豁免、桌面淡化、全部设置默认值和中文面板原字节保留。没有 Audio、MemTrim、进程清理、温控伪装、系统省电写入、`dlclose`、新 daemon/定时器。按需安装不等于不注入，本 dylib 仍可能在符合原过滤范围的进程映射。

## 验证

- 固定 `.18` 三份源文件及其独立 SHA-256，`tools/lazy_network_scope.py` 仅接受精确变换；历史 manifest 不把本版新 hash 回填成“旧源保留”。其余生产文件必须逐字等于 `.18`。
- 新原生夹具编译真实 Logos 输出，并 mock 系统提供者；验证启动设置矩阵、通知重读/幂等、关后透传、进程排除、构造器顺序与符号失败重试，以及原始方法调用和 socket 策略。定向变异必须编译成功后被指定断言拒绝；编译失败、崩溃或超时不算 kill。
- Linux `--validate-only` 只验证源和真实 Logos 生成，不算 macOS 原生执行。macOS Foundation/实际 iOS 包编译及最终 DEB 审计以 CI 和交付证据为准，不在文档预写通过数。
- 安装次数减少不是内存 MB、CPU 时间、帧率、120Hz、温度或电池收益；无法由 mock 证明设备 dyld/AMFI/PAC、真实通知时序、网络或第三方 hook 链效果。

## 真机验收及回退

安装后重载 SpringBoard，完全退出并重开设置和目标 App。在同设备/网络环境比较：TCP 关闭时日常请求正常；App 存活时开启 TCP/Network 后新连接/新配置按设定生效；反复切换无崩溃或重复 hook 症状。不要用切换设置后的旧会话判断新配置，也不要用单次总内存截图推断节省量。异常时关闭相应选项、重开 App；必要时用原 0.5.18 DEB 降级并重载，偏好不迁移不清除。
