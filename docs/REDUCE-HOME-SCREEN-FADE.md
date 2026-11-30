# 减少桌面淡化：0.5.4 实验构建

日期：2026-11-30。目标环境沿用 iPhone 13 Pro / iOS 16.6.1 / RootHide。

## 本轮范围与基线

用户取消上一对话末尾的“黑名单内 App 开合转场仍加速”调研，并选择减少淡化或变暗。该调研没有修改源码，不需要反向补丁；不删除分支、既有交付或 0.5.3 修复。

本实验基于已交付的 `5f342f696b5d7d657077521145f4d83a678d3cdc`，分支为 `codex/relaxtune-reduce-visual-dimming-20261130`。不迁移或覆盖任何已有偏好；本轮将新实验包版本独立设为 **0.5.4**，不覆盖旧 0.5.3 包。源码版本更新本身不等于已经构建、上传或通过实机测试，须核对对应 Actions 和实际交付文件。

## 功能及限制

- 新偏好键 `ReduceHomeScreenFade`，标签“减少桌面淡化（实验）”，**默认关闭**。它独立于加速等级，但受总开关、当前进程排除状态和系统 Reduce Motion 保护。
- 仅在 SpringBoard 进程安装两个 `fadesHomeScreen` getter hook：`SBScaleIconZoomAnimator` 和 `SBCrossfadeIconZoomAnimator`。
- 动态类必须精确匹配白名单；目标图标必须是 `SBApplicationIcon` 或其子类。文件夹专用 animator、未知子类和无法识别的目标不接受实验覆盖。
- 安装时验证 getter 返回类型和参数数量；调用时再验证动态接收者的 `fadesHomeScreen` 和 `targetIcon` 签名，防止不兼容子类从 `super` 路径受到父类 hook 间接影响。
- 锁状态必须全部可读：`isUILocked`、`isLockScreenVisible`、`isUIUnlocking` 均有正确签名且均为 false；缺失、异常或任一状态为 true 时保持原返回值。
- 只会将满足全部条件的原值 YES 改为 NO；不会把 NO 改为 YES。此处是布尔淡化策略，不是经过校准的 50% 淡化强度。

**不是本轮功能：**全局 UIView alpha / CALayer opacity、App 快照交叉淡化、屏幕或背光亮度、所有黑色 scrim、模糊强度、动画倍率、弹簧或时长参数。没有实现目标 App 名单对 SpringBoard 转场的特殊逻辑，也不应把这项已取消的工作重新加回。

“文件夹开合被排除”不等于“从文件夹内启动 App 永远没有效果”；后者仍可能属于允许的 App 转场。保护条件是代码层面的保守筛选，不是所有锁屏/唤醒阶段绝对不受影响的实机证明。

## 验证记录

本地已完成：

| 检查 | 结果 |
| --- | --- |
| 现有偏好/元数据、ProMotion adapter、动画 fixture namespace | PASS |
| 新偏好默认值、hook 目标、禁用全局写入、测试隔离等静态保护 | PASS（仅源码检查） |
| C 核心 O0 / O2、网络策略 | PASS |
| 手动内核模块语法及 8 项测试 | PASS（见超时说明） |
| Logos internal 生成 | PASS |
| 生产新模块、入口、Settings 真实 iOS16.5 SDK 语法检查 | arm64 / arm64e 均 PASS |
| 新原生夹具及带命名隔离的 Logos 输出语法检查 | arm64 / arm64e 均 PASS |
| `git diff --check` | PASS |

原内核测试固定每次子进程最多 20 秒，首次在 `test_preexisting_target_is_not_owned` 超时。保留首次失败日志后，仅通过仓库外的本地包装器放宽为 120 秒，8 项全部通过；**没有修改产品内核脚本或仓库内的内核测试**。不是通过删除测试或修改产品逻辑消除失败。

下列文件与基线逐字节相同：`src/Animation.x`、`Animation.h`、`AnimationSettings.h`、`Network.x`、`Refresh.x`、`tests/test_animation_hooks.m`、`prefs/RootController.m`、`RelaxTune.plist`。`control` 仅将版本改为 0.5.4，高刷适配测试的固定版本断言同步更新；没有改变 provider 或高刷守卫。

新增 macOS 原生夹具覆盖总开关/实验开关、原值 NO、排除、Reduce Motion、锁定/可见/解锁中、未知目标、异常、文件夹/未知子类、错误 ABI、部分锁状态未知，以及子类 ABI 漂移调用 super 和继承无自有实现。上轮本地仅做了这些夹具的语法检查；**不能据此声称原生执行通过**。

本轮 0.5.4 CI 配置在完整构建前实际执行上述夹具（默认模式及九种独立负例模式）、现有动画夹具和 App 排除测试，再进行 Theos 链接/RootHide DEB 构建、解包复核及产物上传。是否已经成功必须查看对应分支/commit 的 Actions 结果和交付记录，配置中的命令不等于成功证据。

**仍需目标设备验证：**iOS 16.6.1 运行时存在性及调用路径、实机安装、锁屏/解锁边缘状态与录屏 A/B。0.5.3 旧 DEB 不包含本实验；0.5.4 实验通过独立分支交付，不合并 main，不创建 tag 或 Release。

## 接口依据

实际读到的邻近版本 runtime declarations 只能证明名字、类型与继承关系，不能证明 iOS 16.6.1 的方法体、效果或清理行为：

- iOS 17 dump 固定提交 `d1d960dfaa4107765dd7fcf891e4967c0930d5fd`：
  - https://github.com/MTACS/iOS-17-Runtime-Headers/blob/d1d960dfaa4107765dd7fcf891e4967c0930d5fd/PrivateFrameworks/SpringBoardHome.framework/SBScaleIconZoomAnimator.h
  - https://github.com/MTACS/iOS-17-Runtime-Headers/blob/d1d960dfaa4107765dd7fcf891e4967c0930d5fd/PrivateFrameworks/SpringBoardHome.framework/SBCrossfadeIconZoomAnimator.h
- iOS 16 dump `qingralf/iOS16-Runtime-Headers` 固定提交 `419e481cabff3393288aaa436f2d98e27bc2ed57` 缺少 SpringBoardHome/SpringBoard 目录，不能从此缺口推出系统没有这些类，也不能据此认定兼容。

因此保持默认 OFF、未知接口不覆盖，并明确标为本地实验；不能宣称已经修复所有变暗、已在 iOS 16 生效或实机更流畅。
