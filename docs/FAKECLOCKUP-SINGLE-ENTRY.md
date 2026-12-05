# FakeClockUp · 0.5.12 中文单入口集成

## 使用与升级

本版只有 **设置 → cc优化系统 → FakeClockUp 动画设置** 入口。外部 PreferenceLoader 文件 `Library/PreferenceLoader/Preferences/FakeClockUp.plist` 已从包中删除，内部的 `FakeClockUp.bundle`、动画 `FakeClockUp.dylib` 和 UIKit 注入 Filter 仍保留。两个入口原本指向同一面板，不是两份引擎。

0.5.10 的 `RTRootController -rtOpenFakeClockUp:` 通过 `jbroot()` 定位 bundle 并显式 `loadAndReturnError:`、校验 `principalClass`、设置 specifier/parent/root 后 push；不读取外部入口 plist。因此本次不修改该处理器或任何动画、高刷生产源码，只删除重复入口和过时说明。

以正常包管理器覆盖升级后，重载 SpringBoard，再从多任务完全退出后重开“设置”，使列表和已加载 bundle 刷新。本版不自动卸载模块、重载或重置偏好，也不增加 postinst 等脚本。不要与独立 FakeClockUp 同装；仍有包冲突声明。若不是由此包拥有的额外入口或已单独安装另一份插件，应由对应包管理器处理，不以猜测路径的删除脚本掩盖问题。

## 保留边界

- 中文面板精确沿用已交付 0.5.11：SHA256 `635b5568d068f08b905ff1ed3399df746acbabbc7a3d446ee8d7d6f5c53d3a37`，237792 字节，双 arm64/arm64e。
- 0.5.11 中文专版将每架构 47 个 UI CFString 改为 UTF-16 常量，包含 19 个速度显示标题；品牌、作者、版权保留。数值、`duration` 等设置键、模式逻辑与第三方 App 名称不翻译。它固定显示简体中文，不是动态语言切换。
- 仅在原已映射 `__TEXT` 头部零填充存文字，保留文件/section 几何、CFString 地址/ISA、所有指令/非目标常量/链元数据。arm64 数据指针格式6 target36位，arm64e 格式12 target43位。现有无 CMS 的 CodeDirectory 页哈希更新不代表取得标准可信签名。
- 原九供体文件中，七份仍逐字保留（含引擎/Filter/Info/许可证/图标），一份是标注的中文面板派生文件，一份顶层入口不再打包。`original_donor_files` 保留原九文件来源证据；`files` 列出当前八个供体衍生 payload，新增中文声明另列于 `localization.notice_path`。
- ProMotion120 1.0.15-1 原二进制/Filter、RelaxTune 其余生产源码/开关/默认值/手动内核脚本不变。构建产物因重新链接可能有 UUID/派生签名变化，不能宣称与旧 DEB 所有编译二进制逐字相同。

## 可复现的中文补丁

原始面板固定保存为 `third_party/fakeclockup/original-preferences.bin`（不打包到设备），补丁与映射在 `tools/fakeclockup/`。Python3 及 capstone5.0.3 下运行：

```sh
python3 tools/fakeclockup/check_localization.py
python3 tools/fakeclockup/test_negative_controls.py
python3 tests/test_fakeclockup_integration.py
python3 tests/test_fakeclockup_guards.py
```

第一项将固定原始面板重新打补丁，要求与实际源码布局的中文面板逐字相同，再用独立 verifier 验证允许变动区。第二项在篡改后重算有效页摘要，仍必须拒绝指令/selector/设置键/ISA/链指针/Unicode/越界 padding 等 13 项负控。单入口门禁同时拒绝原路径和改名的 FakeClockUp 外部入口。

## 验证边界

CI 编译实际 RootHide 包、运行原生入口 mock 夹具及旧源/变异负控并检查成品，结果以本次实际 Actions 为准。不把已有夹具或静态页摘要当作真实 iOS UIKit 导航/显示布局、dyld/PAC/AMFI、信任缓存、动画效果、帧率、耗电或卡顿改善证明。本版未自动安装到用户设备。原“重载桌面”按钮没有确认框是上游行为，重置设置仍保留原确认框。

仅 iOS16.x Relaxin/RootHide / iphoneos-arm64e，不支持标准 rootless。
