<!-- SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com> -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

<!-- List character: dash (-) -->

# Changelog for next release
*Compatibility fixes for source installs*
- `build_native.py`: Restore clang 22 compatibility by a one-line addition to `legacy_clang.patch`.
- Restore **basic** compatibility of runtime sources with older pdfium versions, on behalf of fallback installation with libreoffice-pdfium, which was broken since 5.14.0 due to a curious side effect of a new errcheck, which lead to double deletion. See {issue}`495` for context. With this release, `import pypdfium2` and rendering should work even with very outdated pdfium down to the version of libreoffice-pdfium that comes with Ubuntu 20.04. See this as a one-off endeavor – compatibility may break again in future releases (whether inadvertently or intentionally), yet we are happy to provide it at this point in time.
