<!-- SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com> -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

<!-- List character: dash (-) -->

# Changelog for next release
- Updated PDFium from `8149` to `8216` and patched up all the breakage again.
  Note, with GCC versions below 14, you'll want to set `LEGACY_GCC=1` to enable a temporary compatibility patch.
  This is about the last version of PDFium that does not mandate Rust to build.
  FWIW, with this release it is still feasible to build PDFium from source on Ubuntu 20.04 (x86_64) natively provided a contemporary compiler (e.g. static clang 23) and the vendored libc++.
  Thanks to Gyeongjae Choi (`@ryanking13`) for providing a fix for the pyodide build.
- Updated gn-dist from `2612` to `2612.1`, which restores build support with python < 3.9 down to 3.6 one last time by patching GN. Future releases of gn-dist will probably require a newer version of python to build GN.
- With sourcebuild packages, `PDFIUM_INFO.hash` is now unconditionally set to the full PDFium build commit SHA, following user requests. (It used to be set only in a `git describe` like fashion.) Dependency hashes can be read out of PDFium's `DEPS` file at the revision in question.
- Remove some copying from autoclose machinery that should be unnecessary but had been retained as an extra precaution in the previous release.
  Optimize out some checks e.g. by plugging in a no-op that implements the same interface.
- With `PDFIUM_PLATFORM=system-search`, fix a blunder in version detection that caused setup to fail with an `AttributeError`. Thanks to `@yibe` and `@yetanotherqubick`.
- Workflow chores and minor improvements. Merry Christmas! 🎄
