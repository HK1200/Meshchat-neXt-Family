# neXt iOS icon source

`logo.svg` is the unchanged neXt logo from Meshchat neXt v0.1.44, commit
`e009accb38bd4308fac27d4927a4b3d9d5a09cff`, at `logo/logo.svg`.
The original project license and third-party notices remain intact.

The committed 1024 × 1024 icon is rendered from that vector over its existing
`#111111` background. It has no alpha channel; iOS supplies the final corner mask.
No generative artwork or smaller raster image is substituted.

To regenerate on Linux with installed Cairo and librsvg, run
`python3 ios/NextRuntimeProbe/generate-app-icon.py` from the repository root.
The normal Xcode build uses the committed PNG and requires no Linux libraries.
`icon-provenance.json` records the source and output digests.
