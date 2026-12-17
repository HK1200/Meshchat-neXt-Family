# SPDX-License-Identifier: 0BSD
"""Exercise the release entitlement reader against real macOS codesign without Apple keys."""
from pathlib import Path
import plistlib
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ios/NextRuntimeProbe'))
from next_testflight import command, require, signed_entitlements


def main():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / 'fixture.c'
        binary = folder / 'fixture'
        plist = folder / 'fixture.plist'
        expected = {'com.apple.security.app-sandbox': True}
        source.write_text('int main(void) { return 0; }\n')
        plist.write_bytes(plistlib.dumps(expected))
        command('xcrun', 'clang', source, '-o', binary)
        command('codesign', '--force', '--sign', '-', '--entitlements', plist, binary)
        command('codesign', '--verify', '--strict', binary)
        require(signed_entitlements(binary) == expected, 'Mac fixture entitlement mismatch')


if __name__ == '__main__':
    main()
