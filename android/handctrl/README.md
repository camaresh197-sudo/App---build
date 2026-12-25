# HandCtrl Android Plugin (MediaPipe Hands 21-point Full Finger Controller)

Runs Google MediaPipe Hand Landmarker (`hand_landmarker.task`, float16, 2 hands, 21 landmarks/hand) on the front camera using CameraX `LIVE_STREAM` mode inside Godot 4.6.3.

## Model download (pinned source, ~7.8 MB)

```bash
mkdir -p android/handctrl/src/main/assets
curl -fSL -o android/handctrl/src/main/assets/hand_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
```

## Build AAR & install into Godot project

Requires JDK 17, Android SDK 35, and `org.godotengine:godot:4.6.3.stable` from Maven Central:

```bash
gradle -p android/handctrl assembleRelease
mkdir -p godot/hula/addons/handctrl/bin
cp android/handctrl/build/outputs/aar/handctrl-release.aar godot/hula/addons/handctrl/bin/
```

## Enable in Godot export (`godot/hula/export_presets.cfg` + CI)

1. Enable plugin `res://addons/handctrl/plugin.cfg` in `project.godot` (`[editor_plugins]`).
2. In `export_presets.cfg` `[preset.0.options]`:
   - `gradle_build/use_gradle_build=true`
   - `permissions/camera=true`
3. In `.github/workflows/godot-apk.yml` (only when approved):
   - Download `hand_landmarker.task` into `android/handctrl/src/main/assets/`.
   - Build `handctrl-release.aar` and copy to `godot/hula/addons/handctrl/bin/`.
   - Install Android build template (`godot --headless --path godot/hula --export-debug Android`).
4. Install the fresh APK on the phone (update packs cannot add `CAMERA` permission or native AARs).

## Godot runtime fallback

If running on desktop, headless smoke test, or an older APK without `HandCtrl`, `godot/hula/scripts/hand_ctrl.gd` automatically falls back to keyboard/touch simulation with animated 21-point hand skeletons so the level and calibration flow always run cleanly.
