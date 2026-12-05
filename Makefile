ARCHS = arm64 arm64e
TARGET = iphone:clang:latest:16.0
THEOS_PACKAGE_SCHEME ?= roothide

# The imported provider is the supplied arm64e RootHide binary, not a rebuilt
# rootless module. Do not silently package it as a standard rootless build.
ifneq ($(THEOS_PACKAGE_SCHEME),roothide)
$(error This ProMotion120 integration requires THEOS_PACKAGE_SCHEME=roothide)
endif

include $(THEOS)/makefiles/common.mk

TWEAK_NAME = RelaxTune
RelaxTune_FILES = src/Tweak.x src/VisualDimming.x src/Refresh.x src/Network.x src/Settings.m
RelaxTune_FRAMEWORKS = UIKit QuartzCore Foundation
RelaxTune_CFLAGS = -Isrc
RelaxTune_OBJCFLAGS = -fobjc-arc

ifeq ($(THEOS_PACKAGE_SCHEME),roothide)
RelaxTune_CFLAGS += -DRT_ROOTHIDE=1
RelaxTune_LDFLAGS += -lroothide
RelaxTunePrefs_LDFLAGS += -lroothide
endif

include $(THEOS_MAKE_PATH)/tweak.mk

BUNDLE_NAME = RelaxTunePrefs
RelaxTunePrefs_FILES = prefs/RootController.m prefs/MemTrimBridge.m
RelaxTunePrefs_INSTALL_PATH = /Library/PreferenceBundles
RelaxTunePrefs_PRIVATE_FRAMEWORKS = Preferences
RelaxTunePrefs_FRAMEWORKS = UIKit Foundation
RelaxTunePrefs_CFLAGS = -fobjc-arc -Isrc
RelaxTunePrefs_LDFLAGS += -F$(THEOS_PROJECT_DIR)/work/frameworks
RelaxTunePrefs_RESOURCE_DIRS = prefs/Resources

include $(THEOS_MAKE_PATH)/bundle.mk

# This helper drops real/effective/saved root credentials before touching the
# mobile runtime directory. The original MemTrim binaries remain unchanged.
TOOL_NAME = RelaxTuneMemTrimPrepare
RelaxTuneMemTrimPrepare_FILES = installer/MemTrimRuntimePrepare.m installer/MemTrimRuntime.c
RelaxTuneMemTrimPrepare_INSTALL_PATH = /usr/libexec
RelaxTuneMemTrimPrepare_FRAMEWORKS = Foundation
RelaxTuneMemTrimPrepare_CFLAGS = -Iinstaller -Wall -Wextra -Werror
RelaxTuneMemTrimPrepare_OBJCFLAGS = -fobjc-arc
RelaxTuneMemTrimPrepare_LDFLAGS = -lroothide
include $(THEOS_MAKE_PATH)/tool.mk
