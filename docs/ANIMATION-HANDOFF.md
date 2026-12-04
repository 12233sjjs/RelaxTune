# 0.5.7 动画完成阶段衔接优化

## 范围与契约

基线：`ae4a67e71efa68d1d51c8b42c81d6364f0bd7913`（0.5.6）。生产代码只允许修改 `src/Animation.x` 的完成阶段计时作用域；高刷、淡化、网络、偏好和注入范围保持原样。

旧实现用线程局部的 `RTAnimationDepth`、`RTPropertyAnimationDepth` 和 `RTBypassingNestedDuration` 防止同一原调用内部转发被重复加速。这些保护对 animations block 中的普通嵌套仍然必要，但同步完成时，completion 里创建的独立下一阶段也可能被误认为原调用尚未结束的内部转发。

本版只在 completion **真正执行时**：

1. 保存调用当时的上述三个局部值。
2. 临时置为 `0 / 0 / NO`，让新的完成阶段独立按现有规则决定时长与 delay。
3. 原样调用用户 completion；`BOOL` 或 `UIViewAnimatingPosition` 不修改、不吞回调。
4. 在 `@finally` 恢复进入回调时的状态，包括异常传播路径。

延迟回调不会捕获注册时的旧深度。回调没有被延期、重调度或增加等待，也不调整 callback 次数。没有 completion 时仍传 nil。保留 folder/wake/unlock 上下文，不把被这些策略排除的阶段强制加速。

例如等级 1.5 的速度仍为 `1 + 0.9 × 1.5 = 2.35`。符合既有资格的下一段 duration=0.3、delay=0.1 应独立得到约 0.127660、0.042553 秒，不因父调用恰好同步完成而保持 0.3、0.1 秒。此例说明计时一致性，不是目标设备的实测帧时。

## 保留边界

- 所有偏好 key、默认值、有效已保存值不变；不把本次测试时关闭的开关强制打开。
- 倍率公式、0.12–1.0 秒资格范围、曲线、spring 参数不变；不扩大全局 hook 或类白名单。
- animations block 的普通嵌套仍继承父级；显式 OverrideInheritedDuration 保留既有规则。
- 主库 Filter 与 manual-loader-only helper Filter 不变。
- 高刷原件 SHA256 仍为 `6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07`；启动门控、重载要求不变。
- 文件夹、唤醒/解锁、桌面淡化、音效不打包、网络及手动内核脚本不变。
- `dist/` 是历史 0.5.1 归档；新成品只取本次提交对应的 Actions artifact，不混用旧审计。

## 验证与限制

新增真实 Logos 生成的 Objective-C fixture 覆盖 completion 连续阶段，并将相同夹具与固定 0.5.6 源码链接，要求旧源产生受控差异、当前源码通过；保留原有 spring direct/forward、App 进程、wake/unlock、异常、排除、淡化和包校验。

最终执行状态及精确提交、DEB hash 以对应 Actions / `DELIVERY.md` 为准。Linux C 模型、源码断言和 macOS fake UIKit 均不代表 iOS 私有 SpringBoard 渲染器，不证明实际设备上会同步完成，也不证明全部卡顿来自本问题。当前不宣称真机安装、面板 Hz/FPS、帧时间、功耗、温控、PAC/AMFI 或长期稳定性验收通过。
