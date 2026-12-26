#! /usr/bin/env python3
# SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com>
# SPDX-License-Identifier: Apache-2.0 OR BSD-3-Clause
# Related work: https://github.com/tiran/libpdfium and https://aur.archlinux.org/packages/libpdfium-nojs

import os
import re
import sys
import json
import shutil
import argparse
from pathlib import Path
import urllib.request as url_request

# local
from base import *
from _build_helpers import *
from stl import cached_property, ArgparseCompatParser

_CR_PREFIX = "https://chromium.googlesource.com/"
DEPS_URLS = dict(
    pdfium     = "https://pdfium.googlesource.com/pdfium",
    build      = _CR_PREFIX + "chromium/src/build",
    abseil     = _CR_PREFIX + "chromium/src/third_party/abseil-cpp",
    fast_float = _CR_PREFIX + "external/github.com/fastfloat/fast_float",
    dragonbox  = _CR_PREFIX + "external/github.com/jk-jeon/dragonbox",
    # vendorable dependencies
    icu         = _CR_PREFIX + "chromium/deps/icu",
    buildtools  = _CR_PREFIX + "chromium/src/buildtools",
    libcxx      = _CR_PREFIX + "external/github.com/llvm/llvm-project/libcxx",
    libcxxabi   = _CR_PREFIX + "external/github.com/llvm/llvm-project/libcxxabi",
    llvm_libc   = _CR_PREFIX + "external/github.com/llvm/llvm-project/libc",
    freetype    = _CR_PREFIX + "chromium/src/third_party/freetype2",
    jpeg_turbo  = _CR_PREFIX + "chromium/deps/libjpeg_turbo",
    nasm_source = _CR_PREFIX + "chromium/deps/nasm",
    libpng      = _CR_PREFIX + "chromium/src/third_party/libpng",
    zlib        = _CR_PREFIX + "chromium/src/third_party/zlib",
    harfbuzz    = _CR_PREFIX + "external/github.com/harfbuzz/harfbuzz",
    simdutf     = _CR_PREFIX + "chromium/src/third_party/simdutf",
    libyuv      = _CR_PREFIX + "libyuv/libyuv",
    highway     = _CR_PREFIX + "external/github.com/google/highway",
    # unittests
    gtest      = _CR_PREFIX + "external/github.com/google/googletest",
    test_fonts = _CR_PREFIX + "chromium/src/third_party/test_fonts",
)
SOURCES_DIR = ProjectDir / "sbuild" / "native"
PDFIUM_DIR = SOURCES_DIR / "pdfium"
PDFIUM_DIR_build = PDFIUM_DIR / "build"
PDFIUM_3RDPARTY = PDFIUM_DIR / "third_party"
CUSTOM_TOOLCHAIN_DIR = PDFIUM_DIR_build/"toolchain"/"linux"/"custom"

DefaultConfig = {
    "is_debug": False,
    "use_glib": False,
    "use_siso": False,
    "treat_warnings_as_errors": False,
    "clang_use_chrome_plugins": False,
    "is_component_build": False,
    "pdf_is_standalone": True,
    "pdf_enable_v8": False,
    "pdf_enable_xfa": False,
    "pdf_enable_brotli": False,
    "pdf_use_skia": False,
    "pdf_use_partition_alloc": False,
    "use_sysroot": False,
    "use_cxx23": False,
}


# for docs / available options, see the comments in //build/toolchain/gcc_toolchain.gni - they're really helpful
# further options e.g. enable_linker_map, extra_asmflags, shlib_extension
# see also https://chromium.googlesource.com/chromium/src/+/6488187212e7e2f1c1decb5dcf72d4fce888428a/build/toolchain/linux/unbundle/
CUSTOM_TOOLCHAIN_TEMPL = """\
import("//build/toolchain/gcc_toolchain.gni")

gcc_toolchain("default") {
  cc = "%(CC)s"
  cxx = "%(CXX)s"
  ld = cxx
  
  _toolprefix = "%(TOOLPREFIX)s"
  ar = _toolprefix + "ar"
  nm = _toolprefix + "nm"
  readelf = _toolprefix + "readelf"
  
  extra_cflags = getenv("CFLAGS")
  extra_cppflags = getenv("CPPFLAGS")
  extra_cxxflags = getenv("CXXFLAGS")
  extra_ldflags = getenv("LDFLAGS")
  
  toolchain_args = {
    current_cpu = current_cpu
    current_os = current_os
  }
}
"""


class DepsFetcher:
    
    def __init__(self, deps_info, vendor_deps=None, may_force_repo=False):
        self.deps_info = deps_info
        self.vendor_deps = vendor_deps
        self.may_force_repo = may_force_repo

    def fetch(self, name, target_dir, reset=False, force_repo=False):
        if target_dir.exists():
            if force_repo and not (target_dir/".git").exists():
                # Directory exists but does not hold the repository. This may happen after unbundling (see below). In that case, delete the directory and proceed.
                shutil.rmtree(target_dir)
            elif reset:
                log(f"{target_dir.name}: Discarding unstaged changes as per --reset option.")
                run_cmd(["git", "restore", "."], cwd=target_dir)
                return True
            else:
                return False
        mkdir(target_dir)
        revision, url = self.deps_info[name], DEPS_URLS[name]
        #run_cmd(["git", "-c", "advice.detachedHead=false", "clone", "--depth=1", "--revision", revision, url, target_dir.name], cwd=target_dir.parent)  # git >= 2.49.0
        run_cmd(["git", "init"], cwd=target_dir, silent=True)
        run_cmd(["git", "remote", "add", "origin", url], cwd=target_dir, silent=True)
        run_cmd(["git", "fetch", "--depth=1", "origin", revision], cwd=target_dir)
        run_cmd(["git", "-c", "advice.detachedHead=false", "checkout", "FETCH_HEAD"], cwd=target_dir)
        return True
    
    def fetch_or_skip(self, name, target_dir, reset=False):
        if name in self.vendor_deps:
            return self.fetch(name, target_dir, reset=reset)

    def fetch_or_unbundle(self, name, target_dir, reset=False, unbundle_dir=None):
        if name in self.vendor_deps:
            return self.fetch(name, target_dir, force_repo=self.may_force_repo, reset=reset)
        else:
            # unbundle (alternatively, we might call build/linux/unbundle/replace_gn_files.py --system-libraries ...)
            target_dir.mkdir(exist_ok=True)
            unbundle_dir = unbundle_dir or target_dir
            shutil.copyfile(PDFIUM_DIR_build/"linux"/"unbundle"/f"{name}.gn", unbundle_dir/"BUILD.gn")
            return False


DEPS_RE = r"\s*'{key}': '(\w+)'"

class _DeferredDeps:
    
    def __init__(self, deps_fields):
        self.deps_fields = deps_fields
    
    @cached_property
    def deps(self):
        # TODO parse out the gn version for later validation?
        deps_content = (PDFIUM_DIR/"DEPS").read_text()
        result = {}
        for field in self.deps_fields:
            field_re = DEPS_RE.format(key=f"{field}_revision")
            match = re.search(field_re, deps_content)
            assert match, f"Could not find {field!r} in DEPS file"
            result[field] = match.group(1)
        log(f"Found DEPS revisions:\n{result}")
        return result
    
    def __getitem__(self, key):
        out = self.deps[key]
        self.__getitem__ = self.deps.__getitem__  # optimize
        return out


def handle_deps(config, vendor_deps, with_tests):
    
    deps_fields = ["build", "abseil", "fast_float", "dragonbox"]
    
    if "libc++" in vendor_deps:
        deps_fields += ("buildtools", "libcxx", "libcxxabi", "llvm_libc")
    else:
        config["use_custom_libcxx"] = False
    
    for dep in ("icu", "simdutf", "libyuv", "highway"):
        if dep in vendor_deps:
            deps_fields.append(dep)
    
    if "freetype" in vendor_deps:
        deps_fields.append("freetype")
    else:
        config["use_system_freetype"] = True
        config["pdf_bundle_freetype"] = False
    
    if "libjpeg" in vendor_deps:
        deps_fields += ("jpeg_turbo", "nasm_source")
    else:
        config["use_system_libjpeg"] = True
    
    if "libpng" in vendor_deps:
        deps_fields.append("libpng")
    else:
        config["use_system_libpng"] = True
    
    if "zlib" in vendor_deps:
        deps_fields.append("zlib")
    else:
        config["use_system_zlib"] = True
    
    if "harfbuzz" in vendor_deps:
        deps_fields.append("harfbuzz")
    else:
        config["use_system_harfbuzz"] = True
    
    if "lcms2" not in vendor_deps:
        config["use_system_lcms2"] = True
    if "openjpeg" not in vendor_deps:
        config["use_system_libopenjpeg2"] = True
    if "libtiff" not in vendor_deps:
        config["use_system_libtiff"] = True
    
    if with_tests:
        deps_fields += ("gtest", "test_fonts")
    
    return _DeferredDeps(deps_fields)

VendorByDefault = ("libyuv", "highway")
VendorableDeps = ("libc++", "icu", "freetype", "libjpeg", "libpng", "zlib", "lcms2", "openjpeg", "libtiff", "harfbuzz", "simdutf", *VendorByDefault)


_SHIMHEADERS_URL = "https://raw.githubusercontent.com/chromium/chromium/{rev}/tools/generate_shim_headers/generate_shim_headers.py"

def _get_shimheaders_tool(pdfium_dir, rev="main"):
    
    tools_dir = pdfium_dir / "tools" / "generate_shim_headers"
    shimheaders_file = tools_dir / "generate_shim_headers.py"
    shimheaders_url = _SHIMHEADERS_URL.format(rev=rev)
    
    if not shimheaders_file.exists():
        log(f"Downloading {shimheaders_file.name} at revision {rev}")
        mkdir(tools_dir)
        url_request.urlretrieve(shimheaders_url, shimheaders_file)


def get_sources(deps_info, short_ver, with_tests, compiler, compiler_ver, clang_path, no_libclang_rt, reset, vendor_deps, is_pyodide):
    
    full_ver, pdfium_rev, chromium_rev = handle_sbuild_vers(short_ver)
    
    # pass through reset only for the repositories we actually patch
    df = DepsFetcher({"pdfium": pdfium_rev})
    patch_pdfium = df.fetch("pdfium", PDFIUM_DIR, reset=reset)
    if patch_pdfium:
        shared_autopatches(PDFIUM_DIR, nonstatic=(not is_pyodide), system_python=True)
        autopatch(
            PDFIUM_DIR/"testing"/"BUILD.gn",
            r'(\s*)("//third_party/test_fonts")', r"\1# \2",
            exp_count=1, strategy=re.subn
        )
        if sys.byteorder == "big":
            git_apply_patch(PatchDir/"bigendian.patch", cwd=PDFIUM_DIR)
        if is_pyodide:
            git_apply_patch(PatchDir/"unknown_cpu.patch", cwd=PDFIUM_DIR)
            git_apply_patch(PatchDir/"wasm"/"pdfium.patch", cwd=PDFIUM_DIR)
    
    df = DepsFetcher(deps_info, vendor_deps, may_force_repo=reset)
    do_patches = df.fetch("build", PDFIUM_DIR_build, reset=reset)
    # Create pseudo gclient config included by //build
    (PDFIUM_DIR_build/"config"/"gclient_args.gni").write_text("\n".join((
        "build_with_chromium = false",
        "checkout_libpng = true",
    )))
    if compiler is Compiler.gcc:  # regardless of do_patches
        # declare custom GCC toolchain
        mkdir(CUSTOM_TOOLCHAIN_DIR)
        (CUSTOM_TOOLCHAIN_DIR/"BUILD.gn").write_text(
            CUSTOM_TOOLCHAIN_TEMPL % query_envs(CC="gcc", CXX="g++", TOOLPREFIX="")
        )
        # https://crbug.com/402282789
        # gcc_toolchain.gni says on extra_cppflags:
        # > Extra flags to be appended when compiling both C and C++ files. "CPP" stands for "C PreProcessor" in this context, although it can be used for non-preprocessor flags as well. Not to be confused with "CXX" (which follows).
        env_append("CPPFLAGS", "-ffp-contract=off", " ")
    if do_patches:
        git_apply_patch(PatchDir/"legacy_python.patch", cwd=PDFIUM_DIR_build)
        if compiler is Compiler.gcc:
            if compiler_ver < 14:
                git_apply_patch(PatchDir/"legacy_gcc.patch", cwd=PDFIUM_DIR_build)
        elif compiler is Compiler.clang:
            if compiler_ver < 24 or is_pyodide:
                git_apply_patch(PatchDir/"legacy_clang.patch", cwd=PDFIUM_DIR_build)
            if "libc++" not in vendor_deps:
                # historically, https://crbug.com/410883044
                autopatch(
                    PDFIUM_DIR_build/"config"/"BUILDCONFIG.gn",
                    "use_libcxx_modules = is_clang",
                    "use_libcxx_modules = false",
                    exp_count=2
                )
        if is_pyodide:
            git_apply_patch(PatchDir/"wasm"/"build.patch", cwd=PDFIUM_DIR_build)
            wasm_config_dir = PDFIUM_DIR_build/"config"/"wasm"
            mkdir(wasm_config_dir)
            shutil.copyfile(PatchDir/"wasm"/"config.gn", wasm_config_dir/"BUILD.gn")
        elif compiler is Compiler.clang:
            if no_libclang_rt:
                git_apply_patch(PatchDir/"no_libclang_rt.patch", cwd=PDFIUM_DIR_build)
            # TODO should we handle other OSes here?
            # see also https://groups.google.com/g/llvm-dev/c/k3q_ATl-K_0/m/MjEb6gsCCAAJ
            lld_path = clang_path/"bin"/"ld.lld"
            autopatch(
                PDFIUM_DIR_build/"config"/"compiler"/"BUILD.gn",
                'ldflags += [ "-fuse-ld=lld" ]',
                'ldflags += [ {} ]'.format(json.dumps(f"-fuse-ld={lld_path}")),
                exp_count=1
            )
            if Host._libc_name == "musl":
                n_subs = 0
                for pattern in ("-unknown-linux-gnu", "-linux-gnu"):  # two-pass
                    n_subs += autopatch(
                        PDFIUM_DIR_build/"config"/"compiler_cpu_abi.gn",
                        pattern, "-alpine-linux-musl"
                    )
                # confirm there have been a couple of substitutions
                assert n_subs > 3  # probably more
    
    if "libc++" in vendor_deps:
        df.fetch("buildtools", PDFIUM_DIR/"buildtools")
        df.fetch("libcxx", PDFIUM_3RDPARTY/"libc++"/"src")
        df.fetch("libcxxabi", PDFIUM_3RDPARTY/"libc++abi"/"src")
        df.fetch("llvm_libc", PDFIUM_3RDPARTY/"llvm-libc"/"src")
    
    if "libjpeg" in vendor_deps:
        df.fetch("jpeg_turbo", PDFIUM_3RDPARTY/"libjpeg_turbo")
        do_patches = df.fetch("nasm_source", PDFIUM_3RDPARTY/"nasm")
        if do_patches:
            git_apply_patch(PatchDir/"nasm_stdbool.patch", cwd=PDFIUM_3RDPARTY/"nasm")
    elif patch_pdfium:
        git_apply_patch(PatchDir/"system_libjpeg.patch", cwd=PDFIUM_DIR)

    df.fetch("abseil", PDFIUM_3RDPARTY/"abseil-cpp")
    df.fetch("fast_float", PDFIUM_3RDPARTY/"fast_float"/"src")
    df.fetch("dragonbox", PDFIUM_3RDPARTY/"dragonbox"/"src")
    df.fetch_or_skip("freetype", PDFIUM_3RDPARTY/"freetype"/"src")
    df.fetch_or_skip("libpng", PDFIUM_3RDPARTY/"libpng")
    df.fetch_or_skip("zlib", PDFIUM_3RDPARTY/"zlib")
    df.fetch_or_skip("harfbuzz", PDFIUM_3RDPARTY/"harfbuzz"/"src")
    df.fetch_or_unbundle("icu", PDFIUM_3RDPARTY/"icu")
    df.fetch_or_unbundle("simdutf", PDFIUM_3RDPARTY/"simdutf")
    df.fetch_or_unbundle("highway", PDFIUM_3RDPARTY/"highway"/"src", unbundle_dir=PDFIUM_3RDPARTY/"highway")
    df.fetch_or_unbundle("libyuv", PDFIUM_3RDPARTY/"libyuv")

    if with_tests:
        df.fetch("gtest", PDFIUM_3RDPARTY/"googletest"/"src")
        df.fetch("test_fonts", PDFIUM_3RDPARTY/"test_fonts")
    
    if "icu" not in vendor_deps:
        assert not IGNORE_FULLVER, "Need to know the full version to get missing scripts from chromium"
        _get_shimheaders_tool(PDFIUM_DIR, rev=chromium_rev)
    
    return full_ver


def configure(config, compiler, compiler_ver, clang_path, is_pyodide):
    if compiler is Compiler.gcc:
        config["is_clang"] = False
        # this ought to match CUSTOM_TOOLCHAIN_DIR
        config["custom_toolchain"] = "//build/toolchain/linux/custom:default"
        config["host_toolchain"] = "//build/toolchain/linux/custom:default"
        if Host._raw_machine == "aarch64":
            config["libyuv_use_sme"] = False
    elif compiler is Compiler.clang:
        assert clang_path, "Clang path must be set"
        config.update({
            "is_clang": True,
            "clang_base_path": str(clang_path),  # without trailing slash
            "clang_version": compiler_ver,
        })
    else:
        assert False, f"Unhandled compiler {compiler}"
    
    if is_pyodide:
        pyodide_configure(config, compiler)


_SysrootMap = sysroot_cpu = {
    "x86_64":   ("amd64",    "bullseye"),
    "i686":     ("i386",     "bullseye"),
    "armv7l":   ("armhf",    "bullseye"),
    "armv8l":   ("armhf",    "bullseye"),
    "aarch64":  ("arm64",    "bullseye"),
    "ppc64le":  ("ppc64el",  "bullseye"),
    "mips64le": ("mips64el", "bullseye"),
    "mipsle":   ("mipsel",   "bullseye"),
    "riscv64":  ("riscv64",  "trixie"),
}

def handle_sysroot(use_sysroot, config, compiler, vendor_deps):
    
    if not (use_sysroot and sys.platform.startswith("linux") and Host._libc_name == "glibc"):
        return
    
    sysroot_cpu, deb_name = _SysrootMap.get(Host._raw_machine, (Host._raw_machine, "bullseye"))
    sysroot_script = PDFIUM_DIR/"build"/"linux"/"sysroot_scripts"/"install-sysroot.py"
    run_cmd([sys.executable, str(sysroot_script), "--arch", sysroot_cpu], cwd=PDFIUM_DIR)
    
    config["use_sysroot"] = True
    config["sysroot"] = f"//build/linux/debian_{deb_name}_{sysroot_cpu}-sysroot"
    
    if compiler is Compiler.gcc or "libc++" not in vendor_deps:
        log("Warning: --use-sysroot works best with clang and vendored libc++. It may or may not work with GCC / system libc++.")


def build(build_dir, config_dict, with_tests, n_jobs, is_pyodide):
    
    mkdir(build_dir)
    for lib in build_dir.glob(Host.libname_glob):
        lib.unlink()
    
    config_str = serialize_gn_config(config_dict)
    (build_dir/"args.gn").write_text(config_str)
    
    ninja_args = ["-v"]
    if n_jobs is not None:
        ninja_args.extend(["-j", str(n_jobs)])
    targets = ["pdfium"]
    if with_tests:
        targets.append("pdfium_unittests")
    
    build_dir_rel = build_dir.relative_to(PDFIUM_DIR)
    run_cmd(["gn", "gen", str(build_dir_rel)], cwd=PDFIUM_DIR)
    run_cmd(["ninja", *ninja_args, "-C", str(build_dir_rel), *targets], cwd=PDFIUM_DIR)
    
    if is_pyodide:
        pyodide_link(build_dir)


def test(build_dir, vendor_deps, compiler, ignore_test_failure):
    gtest_filter = []
    # obscure failure if either system libc++ or gcc config (or both) are used
    if "libc++" not in vendor_deps or compiler is Compiler.gcc:
        gtest_filter.append("RetainPtr.SetContains")
    # may fail with older zlib (generates different results)
    if "zlib" not in vendor_deps:
        gtest_filter.append("FlateModule.Encode")
    if Host._libc_name == "musl":
        gtest_filter.append("WideString.FormatString")
    if Host._raw_machine in ("armv7l", "armv8l"):
        gtest_filter.append("CFXFaceTest.RenderGlyphOverflowingMatrix")
    elif Host._raw_machine == "s390x":
        gtest_filter.append("CPDFPageImageCacheTest.RenderBug1924")
    if gtest_filter:
        os.environ["GTEST_FILTER"] = "*:-" + ":".join(gtest_filter)
    run_cmd([build_dir/"pdfium_unittests"], cwd=PDFIUM_DIR, check=(not ignore_test_failure))


# TODO(geisserml) refactor to pass along an args object?

def main(build_ver=None, with_tests=False, ignore_test_failure=False, n_jobs=None, compiler=None, clang_path=None, no_libclang_rt=False, clang_as_gcc=False, reset=False, vendor_deps=None, use_sysroot=False, is_pyodide=False):
    
    if build_ver is None:
        build_ver = SBUILD_NATIVE_PIN
    elif build_ver == "latest":
        build_ver = PdfiumVer.get_latest_upstream().build
    elif build_ver == "latest-binaries":
        build_ver = PdfiumVer.get_latest()
    
    if vendor_deps is None:
        vendor_deps = set(VendorByDefault)
    
    if compiler is None:
        if is_pyodide:
            compiler = Compiler.clang
            clang_path = Path(os.environ["PYODIDE_EMSCRIPTEN_DIR"]).parent
        elif shutil.which("gcc"):
            compiler = Compiler.gcc
        elif shutil.which("clang"):
            log("gcc not available, will try clang. Note, you may need to set up some symlinks to match the clang directory layout expected by pdfium. Also, make sure libclang_rt builtins are installed, or pass --no-libclang-rt.")
            compiler = Compiler.clang
        else:
            raise RuntimeError("Neither gcc nor clang installed.")
    
    comp_ver = None
    if compiler is Compiler.gcc:
        comp_ver = get_gcc_version( os.environ.get("CC", "gcc") )
    elif compiler is Compiler.clang:
        if clang_path is None:
            clang_path = Host.usr
        comp_ver = get_clang_version(clang_path)
        if comp_ver < 22 and not is_pyodide:
            log("Warning: Clang below version 22 is not supported with upstream's clang config - implicitly switching to --clang-as-gcc mode. (If that's not what you want, manually patch pdfium's //build and take out this check.)")
            clang_as_gcc = True
            comp_ver = NaN
        if clang_as_gcc:
            env_prepend("PATH", str(clang_path/"bin"), os.pathsep)
            set_envs(CC="clang", CXX="clang++", TOOLPREFIX="llvm-")
            compiler = Compiler.gcc
    if clang_as_gcc:
        env_prepend("CPPFLAGS", "-Wno-unknown-warning-option", " ")
    
    build_dir = PDFIUM_DIR/"out"/"Default"
    config = DefaultConfig.copy()
    log(vendor_deps)
    deps_info = handle_deps(config, vendor_deps, with_tests)
    
    mkdir(SOURCES_DIR)
    full_ver = get_sources(deps_info, build_ver, with_tests, compiler, comp_ver, clang_path, no_libclang_rt, reset, vendor_deps, is_pyodide)
    configure(config, compiler, comp_ver, clang_path, is_pyodide)
    handle_sysroot(use_sysroot, config, compiler, vendor_deps)
    build(build_dir, config, with_tests, n_jobs, is_pyodide)
    if with_tests:
        test(build_dir, vendor_deps, compiler, ignore_test_failure)
    
    return pack_sourcebuild(PDFIUM_DIR, build_dir, "native", full_ver, build_ver, load_lib=(not is_pyodide))


def parse_args(argv):
    
    parser = ArgparseCompatParser(
        formatter_class = argparse.RawTextHelpFormatter,
        description = """\
Build PDFium from source natively with a self-managed checkout and system tools/libraries (depending on config).

This does not use Google's binary toolchain, so it should be portable across different Linux architectures.
Whether this might also work on other OSes depends on PDFium's build system and the availability of a Linux-like system library environment.
See the notes in pypdfium2's README.md for more information.

Note that pdfium is picky about the GN version, and may require newer GN than what stable distributions usually provide. Outdated GN may fail with obscure errors.
We suggest that you `pip install --group gn` which will install an appropriate version of gn-dist from PyPI. gn-dist is also maintained by the pypdfium2 authors.

Likewise, clang users should note that pdfium may expect quite a recent version of clang.
Upstream do not aim for compatibility with clang older than the version they currently use.
We patch for compatibility with the manylinux clang images. For versions older than that, --clang-as-gcc mode is implicitly enabled.

In GCC build mode, the usual environment variables are respected: CC, CXX, CFLAGS, CPPFLAGS, CXXFLAGS, LDFLAGS. Also, a TOOLPREFIX can be set for ar/nm/readelf.
In clang mode, --clang-path lets you choose the clang build used, but flags are not honored yet.

Some params take a default from an environment variable, for easy passthrough with cibuildwheel.\
"""
    )
    
    parser.add_argument(
        "--version",
        dest = "build_ver",
        default = (os.environ.get("PDFIUM_VER") or None),
        help = f"The pdfium version to use. Either a literal version number, or 'main', 'latest' or 'latest-binaries'. Defaults to the pinned version {SBUILD_NATIVE_PIN}, or $PDFIUM_VER if set.",
    )
    parser.add_argument(
        "--test",
        dest = "with_tests",
        action = "store_true",
        default = bool(int( os.environ.get("TEST_PDFIUM", 0) )),
        help = "Whether to build and run tests. Recommended, except on very slow hosts. Defaults to $TEST_PDFIUM.",
    )
    parser.add_argument(
        "--ignore-test-failure",
        action = "store_true",
        default = bool(int( os.environ.get("TEST_IGNORE_FAILURE", 0) )),
        help = "Exercise the test suite but suppress failure as a whole.",
    )
    parser.add_argument(
        "-j", "--jobs",
        dest = "n_jobs",
        type = int,
        metavar = "N",
        help = "The number of build jobs to use. If not given, ninja will choose this value. Pass -j $(nproc) if you wanna make sure this matches the number of processor cores.",
    )
    parser.add_argument(
        "-c", "--compiler",
        type = str.lower,
        help = "The compiler to use (gcc, clang). Defaults to gcc if available.",
    )
    parser.add_argument(
        "--reset",
        action = "store_true",
        help = "Discard unstaged changes on those git repos that we patch, and re-apply the patches. Uses `git restore` under the hood. This is necessary when making a rebuild with different patch configuration (e.g. when switching between gcc <-> clang), but is not enabled by default to avoid unintentional loss of manual changes.",
    )
    # Hint: If you have a simultaneous toolchained checkout, you could use e.g. './sbuild/toolchained/pdfium/third_party/llvm-build/Release+Asserts'
    parser.add_argument(
        "--clang-path",
        type = lambda p: Path(p).expanduser().resolve(),
        help = "Path to clang release folder, if `--compiler clang` is used. By default, we try `/usr` or similar, but your system's folder structure might not match the layout expected by pdfium. Consider creating symlinks as described in pypdfium2's README.md.",
    )
    parser.add_argument(
        "--no-libclang-rt",
        action = "store_true",
        help = "If using clang, whether to patch pdfium so that it does not insist on libclang_rt.builtins.a, and will use the compiler's default instead (commonly libgcc).",
    )
    parser.add_argument(
        "--clang-as-gcc",
        action = "store_true",
        help = "Use gcc build config, but actually build with clang by setting CC, CXX etc. Passing `--compiler clang` is a prerequisite.",
    )
    # nb: libicudata pulled in from the system via `auditwheel repair` is quite big. Using vendored ICU reduces wheel size by about 10 MB (compressed).
    parser.add_argument(
        "--vendor",
        dest = "vendor_deps",
        nargs = "+",
        action = "extend",
        help = f"Dependencies to vendor. Possible values: {VendorableDeps}. Use 'all' to vendor all of these libraries."
    )
    parser.add_argument(
        "--no-vendor",
        nargs = "+",
        action = "extend",
        help = "Dependencies not to vendor. Overrides --vendor.",
    )
    parser.add_argument(
        "--use-sysroot",
        action = "store_true",
        default = bool(int( os.environ.get("USE_SYSROOT", 0) )),
        help = "Attempt to build with one of upstream's sysroots. This should help achieve a lower glibc requirement. This option is Linux glibc only, and ignored on other platforms. If no sysroot is available for the host CPU, this will fail. Probably only effective in clang build mode.",
    )
    parser.add_argument(
        "--pyodide",
        dest = "is_pyodide",
        action = "store_true",
        default = bool(os.environ.get("PYODIDE")),
        help = "Indicate that build_native.py is running in an emscripten cross environment as provided by `pyodide build`, and should target WASM. Automatically enabled if $PYODIDE is set. WARNING: Pyodide support is experimental.",
    )
    
    args = parser.parse_args(argv)
    if args.compiler:
        args.compiler = Compiler[args.compiler]
    if args.vendor_deps:
        if args.vendor_deps == ["all"]:
            args.vendor_deps = set(VendorableDeps)
        else:
            args.vendor_deps = set(args.vendor_deps)
            # always vendor these unless explicitly in --no-vendor
            args.vendor_deps.update(VendorByDefault)
    else:
        args.vendor_deps = set(VendorByDefault)
    if args.no_vendor:
        args.vendor_deps -= set(args.no_vendor)
    del args.no_vendor
    
    return args


def main_cli():
    args = parse_args(sys.argv[1:])
    main(**vars(args))


if __name__ == "__main__":
    main_cli()
