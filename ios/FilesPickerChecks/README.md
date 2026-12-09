# Native Files picker diagnostics

This simulator-only probe uses the production export-picker wrapper in a small
nested-sheet/WebKit host. It compares native folder-name actions and records
which ones finish a real Files export of a synthetic, unencrypted file.

A successful diagnostic does not qualify encrypted backups or restore. The
complete neXt native and interface suites remain mandatory. This probe does
not sign for, connect to, or install on any physical device.

Original failures are retained. Each action records its actual Files hierarchy;
only navigation into the exact named folder followed by the real native export
callback qualifies the diagnostic. An inline rename view remaining in the tree
is recorded separately from whether the folder actually opens.

The focused rerun matches the production backup type declaration and records
the actual destination, Save availability and bounded document-provider logs.
The fixture remains synthetic; encrypted backup qualification is separate.

An inventory-only run reports available Apple SDKs/runtimes and executes no app
tests. The optional iOS-major input requires that exact installed runtime; it
never substitutes another OS or qualifies missing tests.

The direct-root variant selects the real **On My iPad** destination and taps
its actual Save control. It separates the file-export callback from incidental
new-folder creation. It uses the same synthetic file and production export
wrapper; it does not qualify encrypted import, restore or folder creation.
Earlier folder-rename failures remain retained with their source and runtime.
