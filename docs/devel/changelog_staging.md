<!-- SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com> -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

<!-- List character: dash (-) -->

# Changelog for next release
- Remove some copying from autoclose machinery that should be unnecessary but had been retained as an extra precaution in the previous release.
  Optimize out the `REMOVE_FROM_TRACKER` check by cleverly plugging in a no-op.
