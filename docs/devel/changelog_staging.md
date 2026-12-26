<!-- SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com> -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

<!-- List character: dash (-) -->

# Changelog for next release
*Compatibility fixes for source installs*
- Build support: Restore clang 22 compatibility by a one-line addition to `legacy_clang.patch`.
  Autodetect the GCC version so you no longer need to manually set `$LEGACY_GCC`.
  Tie the `libyuv_use_sme = false` setting to GCC on aarch64 rather than the GCC version.
  Fix compilation with system libjpeg (the default when running `build_native.py` directly).
  In `build_toolchained.py`, add a fix for `PORTABLE_MODE` and allow enabling by env var for testing.
- Restore **basic** compatibility of runtime sources with older pdfium versions, on behalf of fallback installation with libreoffice-pdfium, which was broken since 5.14.0 due to a curious side effect from using a new errcheck, which led to double deletion crashing the test suite with PDFium builds that predate the success indicator. See {issue}`495` and the relevant commits for details.
- With this release, `import pypdfium2` and rendering should now work even with very outdated pdfium down to the version of libreoffice-pdfium that comes with Ubuntu 20.04. See this as a one-off endeavor – compatibility may break in future releases (whether inadvertently or intentionally), yet we are happy to provide it at this point in time.
