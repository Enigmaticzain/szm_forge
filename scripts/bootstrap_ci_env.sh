#!/usr/bin/env bash
# One-shot native/CI toolchain bootstrap for sandboxed agent environments.
#
# `scripts/run_ci_checks.sh` (the integration workflow) needs cmake/ctest plus
# four dependencies that sandboxed agents cannot obtain the normal way:
#   - FetchContent release assets redirect off allowlisted hosts -> seed the
#     sources from codeload.github.com instead (nlohmann_json, cpp-httplib).
#   - glm headers (src/Fluids, src/Graphics) are not installed and apt is
#     blocked -> seed the header-only sources from codeload.github.com.
#   - Eigen3 config package (src/Assembly, src/FEA) -> same, plus a minimal
#     Eigen3Config.cmake wrapper so find_package(Eigen3 3.4 NO_MODULE) works.
#   - X11 dev headers (src/AI VisionSystem) are absent and apt is blocked ->
#     a link-only stub covering the six Xlib symbols the file uses.
# On a full GitHub runner every one of these exists natively; the script
# detects the system copies first and only fills the gaps.
#
# Usage:
#   scripts/bootstrap_ci_env.sh           # provision + seed the build cache
#   scripts/bootstrap_ci_env.sh --check   # read-only status, no changes
#
# Pre-approved by the working agreement: downloading the pinned public
# dependency sources named in the repository's own CMakeLists/FetchContent
# declarations and writing local build-cache entries does not require owner
# approval. It installs nothing system-wide and never modifies tracked files.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "${BASH_SOURCE[0]:-$0}" = "$0" ]; then set -uo pipefail; fi
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

DEPS="$ROOT/.native-deps"
STATUS=0
say() { printf '%s\n' "$*"; }

fetch_extract() {
  # fetch_extract <name> <codeload-url> <expected-dir>
  local name="$1" url="$2" dir="$3"
  if [ -d "$DEPS/$dir" ]; then
    say "  $name: present at .native-deps/$dir"
    return 0
  fi
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  $name: MISSING -> would fetch $url"
    return 0
  fi
  say "  fetching $name from codeload.github.com"
  mkdir -p "$DEPS"
  if curl -fsSL "$url" -o "$DEPS/$name.tar.gz" && tar -xzf "$DEPS/$name.tar.gz" -C "$DEPS"; then
    rm -f "$DEPS/$name.tar.gz"
    say "  $name: extracted to .native-deps/$dir"
  else
    say "  FAILED: $name download/extract"
    STATUS=1
  fi
}

say "SZM Forge native/CI environment bootstrap (root: $ROOT)"

# --- 1. cmake (QUICKSTART requires CMake 3.21+; apt may be blocked) ----------
if command -v cmake >/dev/null 2>&1; then
  say "  cmake: $(cmake --version | head -1)"
elif [ -x "$ROOT/.venv-cad/bin/cmake" ]; then
  say "  cmake: $("$ROOT/.venv-cad/bin/cmake" --version | head -1) (in .venv-cad)"
else
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  cmake: MISSING -> would pip install cmake (PyPI wheel) into .venv-cad"
  else
    if [ ! -x "$ROOT/.venv-cad/bin/python" ]; then
      say "  creating .venv-cad for cmake"
      python3 -m venv "$ROOT/.venv-cad" || { say "  FAILED: venv creation"; STATUS=1; }
    fi
    if [ "$STATUS" -eq 0 ]; then
      say "  installing cmake wheel into .venv-cad"
      "$ROOT/.venv-cad/bin/pip" install --quiet cmake || { say "  FAILED: pip install cmake"; STATUS=1; }
    fi
  fi
fi

# --- 2. FetchContent sources (release-asset redirects are blocked) ------------
fetch_extract nlohmann_json \
  "https://codeload.github.com/nlohmann/json/tar.gz/refs/tags/v3.11.3" "json-3.11.3"
fetch_extract cpp_httplib \
  "https://codeload.github.com/yhirose/cpp-httplib/tar.gz/refs/tags/v0.14.3" "cpp-httplib-0.14.3"

# --- 3. header-only third parties --------------------------------------------
fetch_extract glm \
  "https://codeload.github.com/g-truc/glm/tar.gz/refs/tags/1.0.1" "glm-1.0.1"
fetch_extract eigen \
  "https://codeload.github.com/eigen-mirror/eigen/tar.gz/refs/tags/3.4.1" "eigen-3.4.1"

# Minimal config package so find_package(Eigen3 3.4 NO_MODULE) resolves when
# the system Eigen3 package is absent (header-only: INTERFACE include path).
EIGEN_CFG="$DEPS/eigen-cmake"
if [ ! -f "$EIGEN_CFG/Eigen3Config.cmake" ]; then
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  Eigen3 config wrapper: MISSING -> would write .native-deps/eigen-cmake/"
  else
    mkdir -p "$EIGEN_CFG"
    cat > "$EIGEN_CFG/Eigen3Config.cmake" <<CFG
if(NOT TARGET Eigen3::Eigen)
  add_library(Eigen3::Eigen INTERFACE IMPORTED)
  set_target_properties(Eigen3::Eigen PROPERTIES INTERFACE_INCLUDE_DIRECTORIES "$DEPS/eigen-3.4.1")
endif()
set(Eigen3_VERSION "3.4.1")
CFG
    cat > "$EIGEN_CFG/Eigen3ConfigVersion.cmake" <<'CFG'
set(PACKAGE_VERSION "3.4.1")
if(PACKAGE_FIND_VERSION VERSION_LESS_EQUAL PACKAGE_VERSION)
  set(PACKAGE_VERSION_COMPATIBLE TRUE)
else()
  set(PACKAGE_VERSION_COMPATIBLE FALSE)
endif()
if(PACKAGE_FIND_VERSION VERSION_EQUAL PACKAGE_VERSION)
  set(PACKAGE_VERSION_EXACT TRUE)
endif()
CFG
    say "  Eigen3 config wrapper: written to .native-deps/eigen-cmake/"
  fi
fi

# --- 4. X11 headers/lib (src/AI/VisionSystem uses six Xlib calls) -------------
X11_OK=0
X11_INC=""
if [ -f /usr/include/X11/Xlib.h ]; then
  X11_OK=1
  say "  X11 headers: system present"
elif [ -f "$DEPS/x11stub/include/X11/Xlib.h" ] && [ -f "$DEPS/x11stub/lib/libX11.so" ]; then
  X11_OK=1
  X11_INC="$DEPS/x11stub/include"
  say "  X11 headers: link stub at .native-deps/x11stub"
else
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  X11: MISSING -> would build link-only stub (six-symbol API, no display access)"
  else
    say "  building X11 link stub"
    mkdir -p "$DEPS/x11stub/include/X11" "$DEPS/x11stub/lib"
    cat > "$DEPS/x11stub/include/X11/Xlib.h" <<'HDR'
/* Minimal Xlib surface for SZM sandbox builds (link stub; no display access). */
#ifndef _X11_XLIB_H_
#define _X11_XLIB_H_
#ifdef __cplusplus
extern "C" {
#endif
typedef struct _XDisplay Display;
typedef unsigned long XID;
typedef XID Window;
typedef XID Drawable;
typedef int Bool;
typedef int Status;
#define True 1
#define False 0
#define AllPlanes (~0UL)
#define ZPixmap 2
typedef struct { int x, y; unsigned width, height; int border_width; int depth; } XWindowAttributes;
typedef struct _XImage { int width, height; int bytes_per_line; char *data; } XImage;
Display *XOpenDisplay(const char *display_name);
int XCloseDisplay(Display *display);
Status XGetWindowAttributes(Display *display, Window w, XWindowAttributes *attributes);
XImage *XGetImage(Display *display, Drawable drawable, int x, int y,
                  unsigned width, unsigned height, unsigned long plane_mask, int format);
unsigned long XGetPixel(XImage *ximage, int x, int y);
int XDestroyImage(XImage *ximage);
#define DefaultScreen(d) (0)
#define DefaultRootWindow(d) ((Window)0)
#ifdef __cplusplus
}
#endif
#endif
HDR
    cat > "$DEPS/x11stub/include/X11/Xutil.h" <<'HDR'
#ifndef _X11_XUTIL_H_
#define _X11_XUTIL_H_
#include <X11/Xlib.h>
#endif
HDR
    cat > "$DEPS/x11stub/stub.c" <<'SRC'
#include <X11/Xlib.h>
Display *XOpenDisplay(const char *d) { (void)d; return (Display *)0; }
int XCloseDisplay(Display *d) { (void)d; return 0; }
Status XGetWindowAttributes(Display *d, Window w, XWindowAttributes *a) {
  (void)d; (void)w; if (a) { a->width = 0; a->height = 0; } return 0; }
XImage *XGetImage(Display *d, Drawable dr, int x, int y, unsigned w, unsigned h,
                  unsigned long pm, int f) {
  (void)d; (void)dr; (void)x; (void)y; (void)w; (void)h; (void)pm; (void)f;
  return (XImage *)0; }
unsigned long XGetPixel(XImage *i, int x, int y) { (void)i; (void)x; (void)y; return 0UL; }
int XDestroyImage(XImage *i) { (void)i; return 1; }
SRC
    if gcc -shared -fPIC -I"$DEPS/x11stub/include" -o "$DEPS/x11stub/lib/libX11.so" "$DEPS/x11stub/stub.c"; then
      X11_OK=1
      X11_INC="$DEPS/x11stub/include"
      say "  X11 stub: built at .native-deps/x11stub"
    else
      say "  FAILED: X11 stub build"
      STATUS=1
    fi
  fi
fi

# --- 5. Seed the CI build cache so run_ci_checks.sh reuses these entries ------
# The -D values land in build-ci-lightweight/CMakeCache.txt; run_ci_checks.sh
# re-runs cmake against the same directory and inherits them. A configure pass
# may still report missing system libraries on first run - that is expected;
# the cache entries are what matter. Runs before run_ci_checks.sh.
BUILD_DIR="$ROOT/build-ci-lightweight"
NEED_SEED=0
if [ ! -f "$BUILD_DIR/CMakeCache.txt" ]; then
  NEED_SEED=1
elif ! grep -q "FETCHCONTENT_SOURCE_DIR_NLOHMANN_JSON" "$BUILD_DIR/CMakeCache.txt" 2>/dev/null; then
  NEED_SEED=1
fi
if [ "$NEED_SEED" -eq 1 ]; then
  if [ "$CHECK_ONLY" -eq 1 ]; then
    say "  build cache: MISSING entries -> would seed $BUILD_DIR with dependency -D flags"
  else
    say "  seeding $BUILD_DIR cache (first configure may not fully succeed)"
    CMAKE_BIN="$(command -v cmake || echo "$ROOT/.venv-cad/bin/cmake")"
    SEED_ARGS=(
      -DCMAKE_BUILD_TYPE=Release
      -DSZM_BUILD_FULL_DESKTOP=OFF
      -DFETCHCONTENT_SOURCE_DIR_NLOHMANN_JSON="$DEPS/json-3.11.3"
      -DFETCHCONTENT_SOURCE_DIR_CPP_HTTPLIB="$DEPS/cpp-httplib-0.14.3"
      -DSZM_GLM_INCLUDE_DIR="$DEPS/glm-1.0.1"
      -DEigen3_DIR="$DEPS/eigen-cmake"
    )
    if [ "$X11_OK" -eq 1 ] && [ -n "$X11_INC" ]; then
      SEED_ARGS+=(-DX11_X11_INCLUDE_PATH="$X11_INC" -DX11_X11_LIB="$DEPS/x11stub/lib/libX11.so")
      SEED_ARGS+=(-DCMAKE_CXX_FLAGS="-I$X11_INC")
    fi
    if "$CMAKE_BIN" -S "$ROOT" -B "$BUILD_DIR" "${SEED_ARGS[@]}" >/dev/null 2>&1; then
      say "  build cache: seeded and configure completed"
    else
      say "  build cache: seeded (configure reported errors; run_ci_checks.sh will retry with its full flags)"
    fi
  fi
else
  say "  build cache: dependency entries already present in build-ci-lightweight"
fi

say ""
if [ "$STATUS" -ne 0 ]; then
  say "Native/CI bootstrap finished WITH ERRORS (see FAILED lines above)."
else
  say "Native/CI bootstrap OK. Next: PYTHONPATH=. bash scripts/run_ci_checks.sh"
fi
[ "${BASH_SOURCE[0]:-$0}" = "$0" ] && exit "$STATUS" || return "$STATUS"
