#!/usr/bin/env bash
# Build a GL stub so OpenCascade (OCP) can be imported in headless containers.
#
# Why: the OCP wheel links libGL.so.1/libXrender.so.1 because OCCT ships its
# visualisation module in the same binaries. The kernel paths used by SZM Forge
# (B-Rep modelling, STEP, mass properties, tessellation) never call OpenGL, but
# the dynamic loader still requires the libraries to resolve.
#
# Prefer installing the real libraries (`apt-get install libgl1 libglx-mesa0`).
# This stub is a documented fallback for CI images and sandboxes that cannot
# install packages. It exports the symbols OCCT references, doing nothing.
#
# Usage:
#   source scripts/cad/headless_gl_stub.sh       # sets LD_LIBRARY_PATH in this shell
#   python scripts/cad/verify_kernel.py
#
set -euo pipefail

SZM_GL_STUB_DIR="${SZM_GL_STUB_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/szm_forge/occt-gl-stub}"
SITE_PACKAGES="${SZM_SITE_PACKAGES:-$(python3 -c 'import site;print(":".join(site.getsitepackages()))')}"
IFS=':' read -ra SITE_DIRS <<< "$SITE_PACKAGES"

if ldconfig -p 2>/dev/null | grep -q "libGL.so.1"; then
    echo "[headless_gl_stub] system libGL present; nothing to do" >&2
    exit 0
fi

if [ ! -f "$SZM_GL_STUB_DIR/libGL.so.1" ]; then
    mkdir -p "$SZM_GL_STUB_DIR"
    work="$(mktemp -d)"
    trap 'rm -rf "$work"' EXIT

    : > "$work/symbols.txt"
    while IFS= read -r library; do
        nm -D --undefined-only "$library" 2>/dev/null \
            | awk '{print $NF}' \
            | grep -E '^(gl|glX|wgl|XRender|XRR|_glapi)' \
            >> "$work/symbols.txt" || true
    done < <(find "${SITE_DIRS[@]}" -name '*.so*' 2>/dev/null \
             | while read -r candidate; do
                   readelf -d "$candidate" 2>/dev/null \
                       | grep -qE 'libGL\.so\.1|libXrender\.so\.1' && echo "$candidate"
               done)

    sort -u "$work/symbols.txt" > "$work/unique.txt"
    count=$(wc -l < "$work/unique.txt")
    if [ "$count" -eq 0 ]; then
        echo "[headless_gl_stub] no OpenGL symbols found in: $SITE_PACKAGES" >&2
        echo "[headless_gl_stub] set SZM_SITE_PACKAGES to the site-packages directory that" >&2
        echo "[headless_gl_stub] contains OCP (for a venv: .venv/lib/python3.X/site-packages)" >&2
        exit 1
    fi

    {
        echo '#include <stdint.h>'
        while read -r symbol; do
            printf 'void %s(void) { }\n' "$symbol"
        done < "$work/unique.txt"
    } > "$work/stub.c"

    cc -shared -fPIC -o "$SZM_GL_STUB_DIR/libGL.so.1" "$work/stub.c"
    cp "$SZM_GL_STUB_DIR/libGL.so.1" "$SZM_GL_STUB_DIR/libXrender.so.1"
    echo "[headless_gl_stub] built $count stub symbols in $SZM_GL_STUB_DIR" >&2
fi

export LD_LIBRARY_PATH="$SZM_GL_STUB_DIR:${LD_LIBRARY_PATH:-}"
echo "[headless_gl_stub] LD_LIBRARY_PATH=$LD_LIBRARY_PATH" >&2
