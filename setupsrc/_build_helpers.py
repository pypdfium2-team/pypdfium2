# SPDX-FileCopyrightText: 2026 geisserml <geisserml@gmail.com>
# SPDX-License-Identifier: Apache-2.0 OR BSD-3-Clause

import os
import re
import sys
import json
import shlex
import shutil
import os.path
from enum import Enum
from base import *  # local

Compiler = Enum("Compiler", "gcc clang")


def _cool_env(cooldown_days, soft=False):
    if "PIP_UPLOADED_PRIOR_TO" in os.environ:
        log(f"Existing cooldown (respected={soft}):", os.environ["PIP_UPLOADED_PRIOR_TO"])
        if soft:
            return os.environ
    log(f"Set cooldown: {cooldown_days}d")
    env = os.environ.copy()
    env["PIP_UPLOADED_PRIOR_TO"] = get_cool_date(cooldown_days)
    return env

def install_buildtools():
    log("Check for ninja/gn and install if missing...")
    # https://github.com/scikit-build/ninja-python-distributions
    # https://github.com/pypdfium2-team/gn-dist/
    if not shutil.which("ninja"):
        env = _cool_env(7, soft=True)
        run_cmd([sys.executable, "-m", "pip", "install", "ninja"], env=env, cwd=None)
    if not shutil.which("gn"):
        # gn-dist is a first-party dependency and pinned to an exact version.
        # To make sure that the pinned requirement can be satisfied, there should be no cooldown.
        install_dep_groups(["gn"], env=_cool_env(0))

def _get_version(exe, extractor):
    output = run_cmd([exe, "--version"], capture=True, cwd=None)
    log(output)
    full_ver = extractor(output).strip()
    ver = int(full_ver.split(".")[0])
    log(f"Determined {os.path.basename(exe)} version {full_ver!r} / {ver!r}")
    return ver

def get_clang_version(clang_root):
    return _get_version(
        str(clang_root/"bin"/"clang"),
        lambda txt: re.search(r"version ([\d\.]+)", txt).group(1)
    )

def get_gcc_version(exe="gcc"):
    return _get_version(
        exe, lambda txt: txt.split("\n", maxsplit=1)[0].split(" ")[-1]
    )


def git_apply_patch(patch, cwd, git_args=()):
    run_cmd(["git", *git_args, "apply", "--ignore-whitespace", "-v", patch], cwd=cwd, check=True)

def _simple_replace(pattern, repl, content):
    return content.replace(pattern, repl), content.count(pattern)

def autopatch(file, pattern, repl, exp_count=None, strategy=_simple_replace):
    log(f"Patch {pattern!r} -> {repl!r} on {file}")
    content = file.read_text()
    content, n_subs = strategy(pattern, repl, content)
    if exp_count is not None:
        assert n_subs == exp_count
    file.write_text(content)
    return n_subs

def autopatch_dir(dir, globexpr, pattern, repl, exp_count=None, strategy=_simple_replace):
    for file in dir.glob(globexpr):
        autopatch(file, pattern, repl, exp_count, strategy=strategy)

def shared_autopatches(pdfium_dir, nonstatic=True, system_python=True):
    autopatch_dir(
        pdfium_dir/"public"/"cpp", "*.h",
        r'"public/(.+)"', r'"../\1"',
        exp_count=None, strategy=re.subn
    )
    autopatch(
        pdfium_dir/"public"/"fpdfview.h",
        "#if defined(COMPONENT_BUILD)",
        "#if 1  // defined(COMPONENT_BUILD)",
        exp_count=1
    )
    if nonstatic:
        # bundle dependencies (e.g. abseil) into the pdfium DLL
        autopatch(
            pdfium_dir/"BUILD.gn",
            'component("pdfium")',
            'shared_library("pdfium")',
            exp_count=1
        )
    if system_python:
        # pdfium > 8015, https://pdfium.googlesource.com/pdfium/+/2ca2e91deab056540c3e05049b4a6029c262ec90
        autopatch(
            pdfium_dir/".gn",
            r'(script_executable) = "(.+)"', rf'\1 = {json.dumps(sys.executable)}',
            exp_count=1, strategy=re.subn
        )


def _to_gn(value):
    if isinstance(value, bool):
        return str(value).lower()
    elif isinstance(value, str):
        return f'"{value}"'
    elif isinstance(value, int):
        return str(value)
    elif isinstance(value, list):
        return f"[{','.join(_to_gn(v) for v in value)}]"
    else:
        raise TypeError(f"Not sure how to serialize type {type(value).__name__}")

def serialize_gn_config(config_dict):
    parts = []
    for key, value in config_dict.items():
        parts.append(f"{key} = {_to_gn(value)}")
    result = "\n".join(parts)
    log(f"\nBuild config:\n{result}\n")
    return result


def handle_sbuild_vers(short_ver):
    if short_ver == "main":
        full_ver = PdfiumVer.get_latest_upstream()
        pdfium_rev = short_ver
        chromium_rev = short_ver
    else:
        assert str(short_ver).isnumeric()
        full_ver = PdfiumVer.to_full(short_ver)
        full_ver_str = str(full_ver)
        pdfium_rev = f"chromium/{short_ver}"
        chromium_rev = full_ver_str
    return full_ver, pdfium_rev, chromium_rev


def git_get_hash(repo_dir):
    return "g" + run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_dir, capture=True)


def pack_sourcebuild(pdfium_dir, build_dir, sub_target, full_ver, build_ver, load_lib=True):

    log("Packing data files for sourcebuild...")
    dest_dir = DataDir/ExtPlats.sourcebuild
    mkdir_clean(dest_dir)
    libname = libname_for_system(Host.system)
    shutil.copy(build_dir/libname, dest_dir/libname)
    
    # We want to use local headers instead of downloading with build_pdfium_bindings(), therefore call run_ctypesgen() directly
    ct_paths = (dest_dir/CTG_LIBPATTERN, ) if load_lib else ()
    run_ctypesgen(dest_dir/BindingsFN, headers_dir=pdfium_dir/"public", ct_paths=ct_paths, version=full_ver.build)
    post_ver = dict(n_commits=(NaN if build_ver == "main" else 0), hash=git_get_hash(pdfium_dir))
    write_pdfium_info(dest_dir, full_ver, origin=f"sourcebuild-{sub_target}", **post_ver)
    
    return full_ver, post_ver


# pyodide documentation references:
# https://pyodide.org/en/latest/development/abi.html
# https://pyodide-build.readthedocs.io/en/latest/how-to/compiler-flags.html
# https://pyodide-build.readthedocs.io/en/latest/how-to/debugging.html#check-active-configuration
# https://emscripten.org/docs/compiling/Dynamic-Linking.html
# https://emscripten.org/docs/tools_reference/emcc.html#arguments
# https://emscripten.org/docs/tools_reference/settings_reference.html
# https://emscripten.org/docs/optimizing/Optimizing-Code.html#how-to-optimize-code

def pyodide_configure(config, compiler):
    # to make a debug build: set "is_debug": True and add "-g" to {C,CXX,LD}FLAGS below
    config.update({
        "target_os": "emscripten",
        "target_cpu": "wasm",
        "pdf_is_complete_lib": True,
        "emscripten_path": os.environ["PYODIDE_EMSCRIPTEN_DIR"],
    })
    env_prepend("CFLAGS", f"{os.environ['CFLAGS_BASE']} -I{os.environ['PYTHONINCLUDE']} -O2", " ")
    env_prepend("CXXFLAGS", f"{os.environ['CFLAGS_BASE']} -O2", " ")
    env_prepend("LDFLAGS", f"{os.environ['LDFLAGS_BASE']} -sSIDE_MODULE=1 -O2", " ")
    env_prepend("CPPFLAGS", "-Wno-unknown-warning-option -Wno-deprecated-pragma", " ")
    if compiler is Compiler.gcc:
        # use the default //build/toolchain/wasm/BUILD.gn toolchain even if base mode is gcc
        # (comment this out if you want to use our plain gcc toolchain)
        del config["custom_toolchain"], config["host_toolchain"]
    else:
        assert compiler is Compiler.clang, compiler

def pyodide_link(build_dir):
    libpdfium_a = build_dir/"obj"/"libpdfium.a"
    libpdfium_so = build_dir/"libpdfium.so"
    ldflags = shlex.split(os.environ["LDFLAGS"])
    em_cmd = ["em++", str(libpdfium_a), "-shared", *ldflags, "-o", str(libpdfium_so)]
    run_cmd(em_cmd, cwd=build_dir)
