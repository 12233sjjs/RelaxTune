import hashlib
import pathlib
import plistlib
import sys

repo_root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root / "tools"))
import remove_high_refresh_scope as high_refresh
high_refresh.audit(repo_root)


def read(path):
    with path.open("rb") as stream:
        return plistlib.load(stream)


root = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else repo_root
if len(sys.argv) > 1:
    libraries = [root / "Library", root / "var/jb/Library"]
    libraries = [path for path in libraries if path.exists()]
    assert len(libraries) == 1, "Package must contain exactly one installation prefix"
    library = libraries[0]
    removed_hashes = {
        "6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07",
        "73d6d16c4dfeca984eea330f6e9408fd8b4ced6dfa45cf779f8590ceee0718ed",
    }
    for candidate in root.rglob("*"):
        assert candidate.name not in {"RelaxTuneProMotion120.dylib", "RelaxTuneProMotion120.plist"}, candidate
        if candidate.is_file() and not candidate.is_symlink():
            assert hashlib.sha256(candidate.read_bytes()).hexdigest() not in removed_hashes, \
                f"Pinned provider/filter bytes under renamed path: {candidate}"
    dynlib_names = {p.name for p in (library / "MobileSubstrate/DynamicLibraries").glob("*.dylib")
                    if p.is_file() and not p.is_symlink()}
    assert dynlib_names == {"RelaxTune.dylib", "FakeClockUp.dylib"}, dynlib_names
    assert not (library / "MobileSubstrate/DynamicLibraries/RelaxTuneNet.dylib").exists(), \
        "Application injection must be optional"
    assert sum(1 for p in library.rglob("*") if p.is_file() and not p.is_symlink()) == 23
    entry_file = library / "PreferenceLoader/Preferences/RelaxTune.plist"
    bundle = library / "PreferenceBundles/RelaxTunePrefs.bundle"
    info_file = bundle / "Info.plist"
    root_file = bundle / "Root.plist"
    filter_file = library / "MobileSubstrate/DynamicLibraries/RelaxTune.plist"
    assert (bundle / "RelaxTunePrefs").is_file(), "Missing settings executable"
    assert (library / "ccSystem/system_tweaks.sh").is_file(), "Missing manual kernel module"
    payloads = list((library / "MobileSubstrate/DynamicLibraries").glob("*.dylib"))
    payloads += [bundle / "RelaxTunePrefs", library / "ccSystem/system_tweaks.sh"]
    for path in payloads:
        binary = path.read_bytes()
        for removed in (b"SBPocketStateMonitor", b"SBThermalController", b"RTLowPower",
                        b"RTPocketThermal", b"RTSunlightThermal", b"RTPowerDecision",
                        b"RTHighRefresh", b"RTRefreshRateDidChange", b"RelaxTuneProMotion120", b"HighRefresh",
                        b"RTGamePower", b"RTGamePerformance", b"GamePerformance",
                        b"GameRestoreLowPower", b"OwnsLowPower", b"RTApplyPower",
                        b"_PMLowPowerMode", b"_CDBatterySaver", b"setPowerMode:",
                        b"LowPowerMode.framework", b"putDeviceInThermalSimulationMode:"):
            assert removed not in binary, f"Removed feature in {path}: {removed!r}"
else:
    entry_file = root / "layout/Library/PreferenceLoader/Preferences/RelaxTune.plist"
    info_file = root / "prefs/Resources/Info.plist"
    root_file = root / "prefs/Resources/Root.plist"
    filter_file = root / "RelaxTune.plist"

assert read(filter_file)["Filter"]["Bundles"] == [
    "com.apple.springboard", "com.apple.springboard.SpringBoardOutofCallUI"
], "Desktop library must not be injected into applications"
# Source trees keep RelaxTuneNet.plist as the optional module's build input; the
# shipped desktop package must not contain it next to the desktop filter.
if filter_file.parent.name == "DynamicLibraries":
    assert not (filter_file.parent / "RelaxTuneNet.plist").exists(), \
        "Desktop package must not ship an application-facing filter"

entry = read(entry_file)["entry"]
info = read(info_file)
settings = read(root_file)["items"]
assert entry["isController"] is True, "Controller bundle must be marked for lazy loading"
assert entry["cell"] == "PSLinkCell"
assert entry["bundle"] == info["CFBundleExecutable"] == "RelaxTunePrefs"
assert entry["detail"] == info["NSPrincipalClass"] == "RTRootController"
switches = {item["key"]: item for item in settings if item["cell"] == "PSSwitchCell"}
assert set(switches) == {"Enabled", "Network", "TCPNoDelay",
                         "ZombieReap", "ReduceHomeScreenFade"}
mode = [item for item in settings if item.get("key") == "BalancedPower"]
assert len(mode) == 1, "Exactly one manual mode selector must retain the existing Boolean key"
assert mode[0]["cell"] == "PSSegmentCell"
assert mode[0]["defaults"] == "com.12233sjjs.relaxtune"
assert mode[0]["default"] is False, "Fresh installations start in normal mode"
assert mode[0]["validTitles"] == ["性能", "均衡", "节能"]
assert mode[0]["validValues"] == [0, 2, 1]
assert all(type(value) is int for value in mode[0]["validValues"]), "Segment values must be integer 0/2/1"
assert mode[0]["label"] == "运行模式"
assert not any(item.get("key") == "HighRefresh" or item.get("label") == "刷新率" for item in settings)
mode_groups = [item for item in settings if item.get("cell") == "PSGroupCell" and item.get("label") == "运行模式"]
assert len(mode_groups) == 1
mode_footer = mode_groups[0].get("footerText", "")
assert "本版本不内置120Hz模块" in mode_footer and "刷新率由iOS和设备硬件自行控制" in mode_footer
assert "保留滚动保护" in mode_footer and "两档保留高刷控制" not in mode_footer
footer, = [i['footerText'] for i in settings if i.get('label') == 'FakeClockUp 动画']
assert '0.65' in footer and '1.54' in footer and '2.5' not in footer and '0.5.17' not in footer
assert settings == read(repo_root / "prefs/Resources/Root.plist")["items"], \
    "Packaged Root.plist must exactly match the audited .27 source settings"
for path in (repo_root / "src/Settings.h", repo_root / "src/Settings.m", repo_root / "src/Tweak.x"):
    text = path.read_text(encoding="utf-8")
    assert "RTHighRefresh" not in text and "RTRefreshRateDidChange" not in text
assert not any(item.get("key") in {"PowerMode", "SavingMode", "NormalMode"} for item in settings), \
    "Do not fork or migrate the existing BalancedPower preference"
expected = {
    "Enabled": ("功能开关（不含动画）", True),
    "Network": ("等待网络恢复", True),
    "TCPNoDelay": ("TCP 小包低延迟", False),
    "ZombieReap": ("自动清理僵尸进程", False),
    "ReduceHomeScreenFade": ("减少桌面淡化（实验）", False),
}
for key, (label, default) in expected.items():
    assert switches[key] == {
        "cell": "PSSwitchCell", "label": label, "key": key,
        "defaults": "com.12233sjjs.relaxtune", "default": default,
    }, f"Non-animation preference changed: {key}"
    assert type(switches[key]["default"]) is bool, key
retired = {"Animations", "AnimationAcceleration", "WakeAnimations",
           "WakeAcceleration", "UnlockAnimations", "UnlockAcceleration"}
assert not any(item.get("key") in retired or item.get("cellClass") == "RTFactorCell"
               for item in settings), "Retired animation controls must not be exposed"
links = [item for item in settings if item.get("id") == "RTFakeClockUpSettings"]
assert links == [{"cell": "PSButtonCell", "label": "FakeClockUp 动画设置",
                  "id": "RTFakeClockUpSettings", "action": "rtOpenFakeClockUp:"}]
assert not any(item.get("bundle") == "FakeClockUp" for item in settings), \
    "Do not restore the broken nested raw PreferenceLoader entry"
assert any("FakeClockUp" in item.get("footerText", "") and
           ("独立开关" in item["footerText"] or "FakeClockUp原开关" in item["footerText"]) and
           "不控制动画" in item["footerText"]
           for item in settings), "Explain that the RelaxTune switch does not control FakeClockUp"
buttons = [item for item in settings if item.get("action") == "rtEditAnimationExclusions:"]
assert len(buttons) == 1 and buttons[0] == {
    "cell": "PSButtonCell", "label": "桌面淡化屏蔽名单",
    "action": "rtEditAnimationExclusions:",
}
assert not any("音效" in item.get("label", "") or item.get("key") == "Audio"
               for item in settings)
if len(sys.argv) == 1:
    controller_source = (root / "prefs/RootController.m").read_text(encoding="utf-8")
    writer = controller_source.split("static void RTWritePreference(NSString *key, id value) {", 1)[1].split("\n}", 1)[0]
    expected_routes = (
        ('if ([key isEqualToString:@"Network"] || [key isEqualToString:@"TCPNoDelay"])\n        channel = CFSTR("com.12233sjjs.relaxtune.network");',),
        ('if ([key isEqualToString:@"ReduceHomeScreenFade"] ||\n             [key isEqualToString:@"AnimationExcludedApps"] || [key isEqualToString:@"ZombieReap"])\n        channel = CFSTR("com.12233sjjs.relaxtune.desktop");',),
        ('else if ([key isEqualToString:@"BalancedPower"])\n        channel = CFSTR("com.12233sjjs.relaxtune.power");',),
        ('else if ([key isEqualToString:@"Enabled"])\n        channel = CFSTR("com.12233sjjs.relaxtune.enabled");',),
    )
    assert all(writer.count(route[0]) == 1 for route in expected_routes), \
        "UI preference writes must route exactly by feature"
    assert 'com.12233sjjs.relaxtune.changed' in writer, "Unclassified preferences keep legacy full reload"
    assert "rtEditAnimationExclusions:(PSSpecifier *)specifier" in controller_source
    assert "RTAnimationExclusionController" not in controller_source
    lifecycle_source = (root / "src/Tweak.x").read_text(encoding="utf-8")
    assert "RTInstallAnimationHooks" not in lifecycle_source
    # Every packaged app entry uses bundle eligibility, never external blacklists.
    settings_source = (root / "src/Settings.m").read_text(encoding="utf-8")
    for removed in ("RootHideConfig.plist", "appconfig", "com.tencent.smoba",
                    "RTIsExcludedApp"):
        assert removed not in settings_source, f"External blacklist exclusion restored: {removed}"
    main_ctor = lifecycle_source.split("%ctor", 1)[1]
    main_guard = main_ctor.index("if (!RTSpringBoard && !RTShouldLoadAppHooks()) return;")
    assert main_guard < main_ctor.index("RTLoadSettings(RTSpringBoard);")
    assert main_guard < main_ctor.index("CFNotificationCenterAddObserver")
    assert main_guard < main_ctor.index("RTInstallVisualDimmingHooks")
    # The split is the point: no application hook code may remain in the
    # desktop library, and no desktop work may appear in the network library.
    for split_out in ("RTInstallAppNetworkHooksIfNeeded", "RTInstallSocketHookIfNeeded",
                      "NSURLSessionConfiguration", "%group RTApps"):
        assert split_out not in lifecycle_source, "Desktop library still carries " + split_out
    net_source = (root / "src/NetTweak.x").read_text(encoding="utf-8")
    net_ctor = net_source.split("%ctor", 1)[1]
    assert net_ctor.index("if (!RTShouldLoadAppHooks()) return;") < net_ctor.index("RTApplyAppSettings();")
    assert "RTInstallVisualDimmingHooks" not in net_source and "RTThermalObserver" not in net_source
    app_installer = net_source.split("void RTInstallAppNetworkHooksIfNeeded(void) {", 1)[1].split("\n}", 1)[0]
    assert app_installer.index("!atomic_load(&RTNetwork)") < app_installer.index("%init(RTApps)")
    assert "atomic_compare_exchange_strong(&RTAppHooksInstalled" in app_installer
    network_source = (root / "src/Network.x").read_text(encoding="utf-8")
    assert "%ctor" not in network_source and "RTLoadSettings(" not in network_source
    socket_installer = network_source.split("void RTInstallSocketHookIfNeeded(void) {", 1)[1].split("\n}", 1)[0]
    assert socket_installer.index("!atomic_load(&RTTCPNoDelay)") < socket_installer.index("MSHookFunction")
    assert "atomic_compare_exchange_strong(&RTSocketHookInstalled" in socket_installer
    assert lifecycle_source.count('"com.apple.springboard.lockstate"') == 1
    assert 'notify_get_state(RTLockToken, &locked)' in lifecycle_source
    assert 'BOOL run = enabled && RTCanReapNow();' in lifecycle_source
    assert 'notify_cancel(RTLockToken)' in lifecycle_source
    for removed in ("RTApplyPower", "setPowerMode:", "LowPowerMode.framework",
                    "GameRestoreLowPower", "OwnsLowPower", "frontDisplayDidChange:"):
        assert removed not in lifecycle_source, f"Removed power path: {removed}"
    assert not (root / "src/PowerPolicy.c").exists()
    assert not (root / "src/PowerPolicy.h").exists()
print("PASS: .19 lazy network entry guards, three modes, retained defaults, independent FCU and preserved non-animation controls")
