#!/usr/bin/env python3
"""Verify the shipped Chinese panel is exactly reproducible from pinned donor."""
from pathlib import Path
import hashlib,json
from localize_preferences import patch,translations
from verify_preferences import check_binary
ROOT=Path(__file__).resolve().parents[2]
original=(ROOT/'third_party/fakeclockup/original-preferences.bin').read_bytes()
shipped=(ROOT/'layout/Library/PreferenceBundles/FakeClockUp.bundle/FakeClockUp').read_bytes()
assert hashlib.sha256(shipped).hexdigest()=='635b5568d068f08b905ff1ed3399df746acbabbc7a3d446ee8d7d6f5c53d3a37'
rebuilt,report=patch(original)
assert rebuilt==shipped,'Shipped Chinese binary does not match deterministic reconstruction'
result=check_binary(original,shipped,translations())
print(json.dumps({k:result[k] for k in ('status','actual_constants','code_pages','no_instruction_changes','no_non_ui_constants_changed','no_chain_metadata_changed','localized_sha256')},indent=2))
