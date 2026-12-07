import pathlib
import plistlib
import sys


def read(path):
    with path.open("rb") as stream:
        return plistlib.load(stream)


root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
if len(sys.argv) > 1:
    libraries = [root / "Library", root / "var/jb/Library"]
    libraries = [path for path in libraries if path.exists()]
    assert len(libraries) == 1, "Package must contain exactly one installation prefix"
    library = libraries[0]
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

assert set(read(filter_file)["Filter"]["Bundles"]) == {
    "com.apple.UIKit", "com.apple.springboard", "com.apple.UserNotificationsUIServer",
    "com.apple.springboard.SpringBoardOutofCallUI"
}

entry = read(entry_file)["entry"]
info = read(info_file)
settings = read(root_file)["items"]
assert entry["isController"] is True, "Controller bundle must be marked for lazy loading"
assert entry["cell"] == "PSLinkCell"
assert entry["bundle"] == info["CFBundleExecutable"] == "RelaxTunePrefs"
assert entry["detail"] == info["NSPrincipalClass"] == "RTRootController"
switches = {item["key"]: item for item in settings if item["cell"] == "PSSwitchCell"}
assert set(switches) == {"Enabled", "Network", "TCPNoDelay", "HighRefresh",
                         "ZombieReap", "ReduceHomeScreenFade"}
mode = [item for item in settings if item.get("key") == "BalancedPower"]
assert len(mode) == 1, "Exactly one manual mode selector must retain the existing Boolean key"
assert mode[0]["cell"] == "PSSegmentCell"
assert mode[0]["defaults"] == "com.12233sjjs.relaxtune"
assert mode[0]["default"] is False, "Fresh installations start in normal mode"
assert mode[0]["validTitles"] == ["正常模式", "省电模式"]
assert mode[0]["validValues"] == [0, 1]
assert all(type(value) is int for value in mode[0]["validValues"]), "Segment values must be integer 0/1"
assert not any(item.get("key") in {"PowerMode", "SavingMode", "NormalMode"} for item in settings), \
    "Do not fork or migrate the existing BalancedPower preference"
expected = {
    "Enabled": ("功能开关（不含动画）", True),
    "Network": ("等待网络恢复", True),
    "TCPNoDelay": ("TCP 小包低延迟", False),
    "HighRefresh": ("ProMotion 120Hz（重启生效）", True),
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
    assert main_guard < main_ctor.index("RTLoadSettings();")
    assert main_guard < main_ctor.index("CFNotificationCenterAddObserver")
    assert main_guard < main_ctor.index("RTInstallVisualDimmingHooks")
    assert main_guard < main_ctor.index("RTInstallAppNetworkHooksIfNeeded();")
    assert main_guard < main_ctor.index("RTInstallSocketHookIfNeeded();")
    app_installer = lifecycle_source.split("void RTInstallAppNetworkHooksIfNeeded(void) {", 1)[1].split("\n}", 1)[0]
    assert app_installer.index("!atomic_load(&RTNetwork)") < app_installer.index("%init(RTApps)")
    assert "atomic_compare_exchange_strong(&RTAppNetworkHooksInstalled" in app_installer
    network_source = (root / "src/Network.x").read_text(encoding="utf-8")
    network_ctor = network_source.split("%ctor", 1)[1]
    network_guard = network_ctor.index("!RTShouldLoadAppHooks()")
    assert network_guard < network_ctor.index("RTLoadSettings();")
    assert network_guard < network_ctor.index("RTInstallSocketHookIfNeeded();")
    socket_installer = network_source.split("void RTInstallSocketHookIfNeeded(void) {", 1)[1].split("\n}", 1)[0]
    assert socket_installer.index("!atomic_load(&RTTCPNoDelay)") < socket_installer.index("MSHookFunction")
    assert "atomic_compare_exchange_strong(&RTSocketHookInstalled" in socket_installer
    for removed in ("RTApplyPower", "setPowerMode:", "LowPowerMode.framework",
                    "GameRestoreLowPower", "OwnsLowPower", "frontDisplayDidChange:",
                    "com.apple.springboard.lockstate"):
        assert removed not in lifecycle_source, f"Removed power path: {removed}"
    assert not (root / "src/PowerPolicy.c").exists()
    assert not (root / "src/PowerPolicy.h").exists()
print("PASS: .19 lazy network entry guards, unchanged manual modes/defaults, independent FCU and preserved non-animation controls")
