# SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com>
# SPDX-License-Identifier: Apache-2.0 OR BSD-3-Clause

# TODO add bindings info (e.g. ctypesgen version, reference/generated, runtime libpaths) ?

__all__ = ("PDFIUM_INFO", )

import json
from pathlib import Path

_NaN = float("nan")

# XXX(ver) refactor work in progress

class _version_class:
    
    def __init__(self):
        with open(self._FILE, "r") as buf:
            data = json.load(buf)
        for k, v in data.items():
            setattr(self, k, v)
        self._hook()
        self.version = self.tag + self.desc
    
    def __repr__(self):
        return self.version
    
    def _craft_desc(self, dirty=False):
        
        local_ver = []
        if self.n_commits != 0:
            local_ver.append(str(self.hash)[:12])  # str(self.n_commits), 
        if dirty:
            local_ver.append("dirty")
        
        desc = ""
        if local_ver:
            desc += "+" + ".".join(local_ver)
        return desc


class _version_pdfium (_version_class):
    
    _FILE = Path(__file__).parent / "version.json"
    major, minor, patch = _NaN, _NaN, _NaN
    
    def _hook(self):
        
        self.flags = tuple(self.flags)
        self.tag = str(self.build)
        self.api_tag = (_NaN, _NaN, self.build, _NaN)
        
        self.desc = self._craft_desc()
        if self.flags:
            self.desc += f":{','.join(self.flags)}"
        if self.origin != "pdfium-binaries":
            self.desc += f"@{self.origin}"


PDFIUM_INFO = _version_pdfium()
"""
PDFium version.

It is suggesed to compare against *build* (see below).

Attributes:
    version (str):
        Joined tag and desc, forming the full version.
    tag (str):
        Version ciphers joined as string.
    desc (str):
        Descriptors (origin, flags) as string.
    build (int):
        Chromium/pdfium build cipher. This value identifies the pdfium version.
    n_commits (int):
        Number of commits after tag at install time. 0 for tagged build commit. ``NaN`` when undetermined.
    hash (str | None):
        PDFium build commit hash (prefixed with 'g'), if :attr:`.origin` is sourcebuild.
    origin (str):
        The pdfium binary's origin.
    flags (tuple[str]):
        Tuple of pdfium feature flags. Empty for default build. (V8, XFA) for pdfium-binaries V8 build.

.. versionchanged:: 5.16
    :attr:`.hash` is now unconditionally set to the full SHA for sourcebuilds. (In prior versions, it was only set if :attr:`.n_commits` > 0 and truncated.)

.. versiondeprecated:: 5.17
    `major`, `minor`, `patch` and `api_tag`.
"""
