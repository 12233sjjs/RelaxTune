from pathlib import Path
p = Path(__file__).with_name('Inventory.x').read_text()
assert 'com.apple.springboard' in p and 'dispatch_after' in p
assert 'class_copyMethodList' in p and 'dladdr' in p and '0HelloSpeed' in p
assert 'method_getTypeEncoding' in p and 'dli_fbase' in p
for forbidden in ('MSHookMessageEx', 'method_setImplementation', 'class_replaceMethod', 'dlopen(', 'mach_vm_read', 'NSLog(@"%p'):
    assert forbidden not in p, forbidden
assert 'emitted < limit' in p and 'limit = 80' in p
assert 'inconclusive' in p
readme = Path(__file__).with_name('README.md').read_text()
for phrase in ('incomplete', 'Zero matches are inconclusive', 'Remove the package', 'no source-level'):
    assert phrase.lower() in readme.lower(), phrase
print('HelloSpeed inventory static safety checks: PASS')
