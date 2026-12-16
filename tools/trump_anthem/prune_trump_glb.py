"""Prune the Trump anthem GLB: drop never-driven shape keys + every zero per-primitive morph target, split the head's
5 material primitives into their own meshes, compact the BIN. Reuses tools/boss_duet/prune_glb_morphs.py.
The face animation is NOT in the GLB (it lives in data_anthem_face.json, driven from anthem.gd), so the mesh has no
weights animation channels to remap here.
Usage: python tools/trump_anthem/prune_trump_glb.py <trump.glb>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "boss_duet")))
import prune_glb_morphs as P

KEEP = {"jawOpen", "viseme_AA", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_MBP", "viseme_FV", "viseme_L",
        "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
        "eyeSquintLeft", "eyeSquintRight", "eyeBlinkLeft", "eyeBlinkRight",
        "cheekSquintLeft", "cheekSquintRight", "noseSneerLeft", "noseSneerRight",
        "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight"}
ALL = {"jawOpen", "jawForward", "jawLeft", "jawRight", "mouthSmileLeft", "mouthFrownLeft", "mouthStretchLeft",
       "mouthDimpleLeft", "mouthUpperUpLeft", "mouthLowerDownLeft", "mouthPressLeft", "cheekSquintLeft",
       "mouthSmileRight", "mouthFrownRight", "mouthStretchRight", "mouthDimpleRight", "mouthUpperUpRight",
       "mouthLowerDownRight", "mouthPressRight", "cheekSquintRight", "mouthPucker", "mouthFunnel", "mouthClose",
       "mouthShrugUpper", "mouthShrugLower", "mouthRollUpper", "mouthRollLower", "mouthLeft", "mouthRight",
       "cheekPuff", "noseSneerLeft", "noseSneerRight", "browDownLeft", "browOuterUpLeft", "browDownRight",
       "browOuterUpRight", "browInnerUp", "eyeBlinkLeft", "eyeWideLeft", "eyeSquintLeft", "eyeBlinkRight",
       "eyeWideRight", "eyeSquintRight", "viseme_AA", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_MBP",
       "viseme_FV", "viseme_L", "earBlownL"}
P.DEAD_SHAPES["trump"] = ALL - KEEP

if __name__ == "__main__":
    for p in sys.argv[1:]:
        P.prune_file(os.path.abspath(p), 1e-5, False)
