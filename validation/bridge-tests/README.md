# MemTrim 设置桥接原生测试记录

## macOS CI 实际运行

- Workflow run: `47497858381`，commit `5c9420be3d5e3d8563da18eef4857ff5280a517e`，分支 `codex/relaxtune-memtrim-integration-20261205`。
- Actual artifact `RelaxTune-MemTrim-bridge-tests` / ID `15922708886`；下载 ZIP SHA-256 `f37b70fff8fffaa283b47e165db8ba9a7d25398033cee533965cb54552fa421e`，已与 GitHub API artifact digest核验。
- macOS / Xcode 16.4 / SDK 15.5：**19/19 正例**（696 项断言）通过；固定 `.12` 原始源码无分类基线的 **86 sentinel** 重现；**26/26 变异**均先成功编译，再由指定场景断言以 exit 1 击中。总结果 `native_executed=true`, `passed=true`。
- 完整结构化原生结果见 `native-results.json`；可复现的可移植清单见 `local-validation.json`。

## 验证边界

这是 macOS Foundation + UIKit/Preferences mock 对真实 `prefs/MemTrimBridge.m` 分类处理器的编译与调用；不是 iOS 设备 Preferences 导航、RootHide 运行环境、dyld/签名信任、MemTrim 原版运行、安装脚本真实生命周期、内存压力/Jetsam 或稳定性验证。

该 Actions run 后续在成品包门禁失败：DEB 根目录 `.` 的归档数字 owner 仍为 macOS runner 的 501:20。桥接测试已通过不等于该次构建包通过。所有权规范化实现及下一轮实际成品复核是单独门禁，见 `tools/memtrim/normalize_package_owners.py`、`tests/test_memtrim_owner_normalizer.py` 和 `tests/test_memtrim_package_metadata.py`。
