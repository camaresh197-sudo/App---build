"""SculptSDF: custom volumetric SDF 3D reconstruction engine for tools/img2model.

Stages:
  1. views.py      - spike-safe sheet cutout, auto panel detection, view pose calibration
  2. cues.py       - 2D exact SDF, medial-axis tubular field, optional local ONNX depth sensor
  3. sdf_engine.py - multi-view smooth SDF hull, concavity/depth carving, single-view volumetric SDF
  4. mesher.py     - watertight Kuhn Marching Tetrahedra, SDF Newton snap, Taubin smooth, cleanup
  5. texturer.py   - Z-buffer occlusion-aware multi-view projection, halo-free 6-chart UV atlas bake
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EngineConfig:
    height: float = 1.0
    grid_res: int = 144          # vertical voxel resolution (128..192)
    smooth_k: float = 0.08       # smooth-max corner rounding fraction of local span
    sdf_smooth: float = 0.65     # narrow-band SDF smoothing sigma (voxels)
    taubin_iters: int = 6        # zero-shrinkage mesh smoothing iterations
    depth_strength: float = 0.22 # depth-carving relief scale (fraction of local thickness)
    use_depth: bool = True       # allow local ONNX depth sensor when available
    atlas_size: int = 1024       # baked UV texture resolution
    target_tris: int = 32000     # optional Blender decimate target (0 = keep raw)
    mode: str = "auto"           # auto | multiview | single
    tol: float = 0.10
    grad: float = 0.045
    bg_mode: str = "auto"
