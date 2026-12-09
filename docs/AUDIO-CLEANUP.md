# 0.5.25 TEST 音频清理

基线：cbc9609625e4841f88ab902c67a314352f1c249d（0.5.24 TEST）。

实际 Makefile 只编译主插件 Tweak/VisualDimming/Network/Settings，以及 FakeClockUpCompatibility。Audio.x、DSP.c 和 Animation.x 原本不编译。本次删除 Audio.x、DSP.c/h、RelaxTuneAudio.plist 和 RTAudio 的声明、存储、Audio 偏好读取。DSP.c/h 原始字节保留于 tests/fixtures/retired_audio，仅供原有 sanitizer 回归测试；历史固定基线目录也是测试数据，不会打包。

每次实际 RTLoadSettings 的偏好读取由14次减至13次，减少一次 CFPreferencesCopyAppValue 及其临时返回对象的处理。缺失、真假或无效类型的旧 Audio 值均不读取、不重写、不迁移。没有新增计时器、通知或缓存。没有测量驻留内存、峰值内存、能耗或真机性能，不能宣称内存收益。

保持 RelaxTune 和 FakeClockUp 的现有 Filter 字节不变。现有 FCU 构造器接纳 SpringBoard 和 com.apple.chrono.WidgetRenderer 前缀，普通应用提前返回。公开加载器证据只有精确 Bundles/Executables 匹配，未确认真实小组件 CFBundleIdentifier/CFBundleExecutable，不能将 UIKit 替换成猜测列表。注入范围收窄未实现。

固定 .24 树清单和被修改文件备份由 tests/audio_cleanup_baseline 保存；当前完整固定清单由测试验证，然后在隔离目录还原精确 .24 树运行原有门禁，不放宽旧门禁。原生启动测试执行当前 Settings/Logos 源，验证13次读取、Audio键零读取及值保留，并用恢复Audio读取的可编译变异验证拒绝。包验证拒绝音频模块、音频状态和音频框架依赖。

仅交付独立分支 CI 官方 RootHide / iphoneos-arm64e 测试 DEB；不安装，不修改 main，不创建 tag 或 Release。动画 .24 的运行时倍率下限、温控、滚动与手动模式保持。
