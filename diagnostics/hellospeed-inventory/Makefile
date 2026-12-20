ARCHS = arm64 arm64e
TARGET = iphone:clang:latest:16.0
THEOS_PACKAGE_SCHEME ?= roothide
ifneq ($(THEOS_PACKAGE_SCHEME),roothide)
$(error RootHide scheme required)
endif
include $(THEOS)/makefiles/common.mk
TWEAK_NAME = HelloSpeedInventory
HelloSpeedInventory_FILES = Inventory.x
HelloSpeedInventory_FRAMEWORKS = Foundation
HelloSpeedInventory_CFLAGS = -fobjc-arc
include $(THEOS_MAKE_PATH)/tweak.mk
