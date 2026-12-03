#!/usr/bin/env bash
# Wren's lean Blender: bpy 5.3 (Blender as a Python module) on CPython 3.13,
# stripped to what Wren uses: open/save .blend, bmesh/mathutils, Cycles CPU and
# Workbench renders, glTF export. Run once per sandbox (~30 s). Idempotent.
#   bash tools/wb/setup.sh            install + strip + self-test
#   bash tools/wb/setup.sh --no-strip install + self-test only
set -euo pipefail
PY=${PY:-python3.13}
command -v "$PY" >/dev/null || { echo "need $PY (bpy 5.3 wheels are CPython 3.13 only)"; exit 1; }
"$PY" -c "import bpy" 2>/dev/null || "$PY" -m pip install -q --break-system-packages bpy==5.3.0
BP=$("$PY" -I -c "import importlib.util,os;print(os.path.dirname(importlib.util.find_spec('bpy').origin))")
before=$(du -sm "$BP" | cut -f1)
if [ "${1:-}" != "--no-strip" ]; then
  V="$BP/5.3"
  # GPU denoisers Wren never has (CUDA, HIP, SYCL): loaded on demand only. The oneAPI,
  # HIP-RT and SYCL Cycles libs are linked into bpy itself, so they must stay.
  rm -f "$BP"/lib/libOpenImageDenoise_device_{cuda,hip,sycl}.so.*
  # Python bindings for USD, MaterialX, OpenVDB, OSL query (the C++ libs stay: bpy links them).
  rm -rf "$V"/python/lib/python3.13/site-packages/{pxr,MaterialX,oslquery,openvdb*.so}
  # Add-ons: keep only Cycles and the glTF exporter (CI and blend_to_glb.py use it).
  for a in "$V"/scripts/addons_core/*/; do
    case "$(basename "$a")" in cycles|io_scene_gltf2) ;; *) rm -rf "$a";; esac
  done
  # Blender's factory prefs still enable these; empty stubs stop six "Add-on not loaded"
  # lines on every run (output Wren would otherwise read each time).
  for n in bl_pkg io_anim_bvh io_curve_svg io_mesh_uv_layout io_scene_fbx pose_library; do
    mkdir -p "$V/scripts/addons_core/$n"
    printf 'bl_info = {"name": "%s (removed)", "blender": (5, 3, 0), "category": "System"}\ndef register(): pass\ndef unregister(): pass\n' "$n" > "$V/scripts/addons_core/$n/__init__.py"
  done
  # UI-only data: brush/node asset library, script templates, preset menus.
  rm -rf "$V"/datafiles/assets "$V"/scripts/templates_py "$V"/scripts/templates_osl
  find "$BP" -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
fi
after=$(du -sm "$BP" | cut -f1)
echo "bpy at $BP: ${before} MB -> ${after} MB"
"$PY" -I "$(dirname "$0")/wb.py" selftest
