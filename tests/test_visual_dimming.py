from pathlib import Path
import plistlib

root = Path(__file__).resolve().parents[1]
production = [root / p for p in ("src", "prefs", "Makefile")]
for path in production:
    text = path.read_text(errors="ignore") if path.is_file() else ""
    for token in ("VisualDimming", "ReduceHomeScreenFade", "AnimationExcludedApps",
                  "RTInstallVisualDimmingHooks", "RTReduceHomeScreenFade"):
        assert token not in text, f"retired desktop-fade symbol remains in {path}: {token}"
items = plistlib.loads((root / "prefs/Resources/Root.plist").read_bytes())["items"]
assert not any(item.get("key") == "ReduceHomeScreenFade" or
               item.get("action") == "rtEditAnimationExclusions:" for item in items)
make = (root / "Makefile").read_text()
assert "src/Tweak.x src/Settings.m" in make and "VisualDimming" not in make
print("PASS: desktop fade feature absent from production/settings/package sources")
