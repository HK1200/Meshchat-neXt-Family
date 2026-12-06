# Embedded runtime privacy declarations

These manifests describe the required-reason APIs in the runtime bundles we
package. They add metadata; they do not change library code, collect data, or
replace upstream licenses and notices.

A read-only import-symbol audit of the actual signed neXt 610.1 package found:

| Framework | Covered imported APIs | Reason |
| --- | --- | --- |
| Python | `stat`/`fstat`/`lstat`, `statfs`/`fstatfs`, `mach_absolute_time` | App-container files, write-space checks, elapsed-time timers |
| `_hashlib`, `_ssl`, `cryptography.hazmat.bindings._rust` | `stat`/`fstat` and, for `_ssl`, `lstat` | App-bundled and app-container certificate/key files |

`C617.1` covers app-container file access; `35F9.1` covers elapsed-time timers;
`E174.1` covers checks before writing files. neXt's RNCP/file importer uses the
free-space result to refuse a transfer or report insufficient storage; the free
space value is not transmitted. The shared Python runtime retains these narrow
usage rules in both apps. App-level declarations are maintained separately.

Apple requires a manifest in each executable/library bundle that uses these
APIs; an app-level manifest alone does not cover an embedded framework. See
[Apple's required-reason API guidance](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api)
and [approved reasons](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype).

`install-framework-privacy.py` audits the built libraries before writing anything.
It adds a manifest only to the reviewed bundles, keeps already-sufficient
upstream metadata byte-for-byte, and refreshes only affected framework seals.
An unexpected covered import or conflicting upstream manifest stops the build
for review. This bounded C-symbol check is not a complete Objective-C/Swift API
or App Privacy-label audit. No Apple account or enrollment is used.

Xcode's seven named test-support frameworks are treated separately only when
building a testable iPhone simulator app. Their identifiers, executables and
versions must match the active Xcode simulator SDK copy. They are never modified
or signed by this helper, and their presence is rejected in production/device
packages. Unknown non-Apple libraries still stop the build for review.
