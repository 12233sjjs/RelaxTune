# DEB 归档数字所有权归一化

> 当前状态：实现与本机便携回归通过；下一轮远端 CI 与真实 RelaxTune 0.5.13 DEB 门禁仍待运行。不得把原 47497858381 失败包称为通过。

旧 CI 的打包机是 macOS 用户，`dpkg-deb --contents` 显示 root/wheel 名称但数据 tar 中数字 UID/GID 仍为 501/20，首次因此在根目录 `.` 被严格门禁拒绝。独立检查确认：固定 0.5.12 输入 DEB 与 MemTrim 0.1.2 供体的 data/control tar 每个条目均为 501/20、root/wheel 名称；不能声称原数值所有权已保留。

当前工作流在 Theos 构建实际 `.deb` 后、解包/元数据门禁前运行 `tools/memtrim/normalize_package_owners.py`。规范器显式解析 Debian ar 的 `control.tar*` 和 `data.tar*`，对两边所有条目（包括目录 `.`、0.5.12 原功能、供体、helper、control 与 maintainer scripts）规范成 UID/GID 0/0、root/wheel；不提取/执行文件。以逐项读回证明普通文件 bytes、路径、mode、type、link、mtime、设备号、PAX 与所有非 owner 元数据未变，验证后原子替换 DEB，并输出 JSON 报告。门禁保持严格：整个 payload/control 都必须数字 owner 0:0，拒绝异常模式、链接/设备和意外入口。

运行命令：

```sh
python3 tests/test_memtrim_owner_normalizer.py
python3 tools/memtrim/normalize_package_owners.py package.deb --report OWNER-NORMALIZATION.json
python3 tests/test_memtrim_package_metadata.py package.deb
```

本机 **13/13** 单元测试通过，覆盖 gzip/xz/bzip2/lzma/未压缩 tar、目录 `.`、长路径/PAX/小数时间、符号/硬链接、设备/FIFO、确定性/幂等、重复/遍历路径拒绝、非法 ar/tar/version、未知压缩与失败原子性。另对原始 MemTrim 供体只读规范化：原输入 SHA-256 `a1cce038aaebd34dbc511046c87a4fc02e682de63edcda665adedb50b7bff8fc` 不变，规范化临时输出可被 `dpkg-deb --info` 正常读取；该结果不是 RelaxTune 集成包。

最终放行仍要求后续 macOS Actions 编译结束后，把实际包规范化，再由 `test_memtrim_package_metadata.py` 和独立 `verify_delivery.py` 检查所有数字 owner、整包字节/模式/非 owner 元数据、设置保留、供体来源与二进制页。构建成功不替代最终 artifact SHA 与实际包读回；本阶段不含真机安装/PAC/AMFI/launchd验收。
