ARCHS = arm64 arm64e
TARGET = iphone:clang:latest:16.0
THEOS_PACKAGE_SCHEME ?= roothide

# This is a RootHide-only package because the build links libroothide; the
# provider binary is retained only in history/test fixtures, not production.
ifneq ($(THEOS_PACKAGE_SCHEME),roothide)
$(error This RelaxTune package requires THEOS_PACKAGE_SCHEME=roothide)
endif

include $(THEOS)/makefiles/common.mk

TWEAK_NAME = RelaxTune RelaxTuneNet FakeClockUp
# Keep the .12 donor in layout only as a pinned input; Theos stages this source
# rebuild over it. CI compares the installed engine byte-for-byte to its product.
FakeClockUp_FILES = src/FakeClockUpCompatibility.x
FakeClockUp_FRAMEWORKS = UIKit QuartzCore Foundation CoreFoundation
FakeClockUp_CFLAGS = -fobjc-arc -Isrc
FakeClockUp_LDFLAGS = -lroothide
RelaxTune_FILES = src/Tweak.x src/VisualDimming.x src/Settings.m
# Application processes load only this library: socket + NSURLSession, three
# preference keys, no desktop timing, no thermal or visual work.
RelaxTuneNet_FILES = src/NetTweak.x src/NetSettings.m
RelaxTuneNet_FRAMEWORKS = UIKit Foundation CoreFoundation
RelaxTuneNet_CFLAGS = -Isrc
RelaxTuneNet_OBJCFLAGS = -fobjc-arc
RelaxTune_FRAMEWORKS = UIKit QuartzCore Foundation
RelaxTune_CFLAGS = -Isrc
RelaxTune_OBJCFLAGS = -fobjc-arc

ifeq ($(THEOS_PACKAGE_SCHEME),roothide)
RelaxTune_CFLAGS += -DRT_ROOTHIDE=1
RelaxTune_LDFLAGS += -lroothide
RelaxTuneNet_CFLAGS += -DRT_ROOTHIDE=1
RelaxTuneNet_LDFLAGS += -lroothide
RelaxTunePrefs_LDFLAGS += -lroothide
endif

include $(THEOS_MAKE_PATH)/tweak.mk

# Application injection is optional: the default package must leave app
# processes untouched. RelaxTuneNet is built, staged for inspection and shipped
# only inside the separate com.12233sjjs.relaxtune.net package.
before-package::
	@find "$(THEOS_STAGING_DIR)" -name 'RelaxTuneNet.dylib' -delete 2>/dev/null || true
	@find "$(THEOS_STAGING_DIR)" -name 'RelaxTuneNet.plist' -delete 2>/dev/null || true
	@echo "RelaxTuneNet: excluded from the desktop package (optional module)"

BUNDLE_NAME = RelaxTunePrefs
RelaxTunePrefs_FILES = prefs/RootController.m
RelaxTunePrefs_INSTALL_PATH = /Library/PreferenceBundles
RelaxTunePrefs_PRIVATE_FRAMEWORKS = Preferences
RelaxTunePrefs_FRAMEWORKS = UIKit Foundation
RelaxTunePrefs_CFLAGS = -fobjc-arc -Isrc
RelaxTunePrefs_LDFLAGS += -F$(THEOS_PROJECT_DIR)/work/frameworks
RelaxTunePrefs_RESOURCE_DIRS = prefs/Resources

include $(THEOS_MAKE_PATH)/bundle.mk
