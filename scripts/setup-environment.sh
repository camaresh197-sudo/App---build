#!/usr/bin/env bash
# Cloud environment setup for App---build. Paste into the environment's setup_script
# (or run by hand from the directory holding the repo checkouts).
# Runs in the directory holding the repo checkouts.
# The clone starts on main; setup-render.sh lives on godot, so fetch it from there.
set -e
R=App---build
if [ ! -d "$R" ]; then echo "no $R checkout; skipping"; exit 0; fi
if [ -f "$R/scripts/setup-render.sh" ]; then
  bash "$R/scripts/setup-render.sh"
elif git -C "$R" fetch -q --depth 1 origin godot \
  && git -C "$R" show FETCH_HEAD:scripts/setup-render.sh > /tmp/setup-render.sh; then
  bash /tmp/setup-render.sh
else
  echo "could not fetch setup-render.sh from godot; skipping render setup"
fi
# Godot 4.6.3 (matches CI) and Blender 5.2.0, plus the GL libraries Blender needs.
if ! command -v godot >/dev/null; then
  wget -q -O /tmp/godot.zip https://github.com/godotengine/godot/releases/download/4.6.3-stable/Godot_v4.6.3-stable_linux.x86_64.zip
  unzip -q -o /tmp/godot.zip -d /opt/godot && ln -sf /opt/godot/Godot_v4.6.3-stable_linux.x86_64 /usr/local/bin/godot
  rm -f /tmp/godot.zip
fi
if ! command -v blender >/dev/null; then
  apt-get update -qq && apt-get install -y -qq libegl1 libgl1 libxkbcommon0 libsm6 libxi6 >/dev/null
  wget -q -O /tmp/blender.tar.xz https://download.blender.org/release/Blender5.2/blender-5.2.0-linux-x64.tar.xz
  mkdir -p /opt && tar -xJf /tmp/blender.tar.xz -C /opt && ln -sf /opt/blender-5.2.0-linux-x64/blender /usr/local/bin/blender
  rm -f /tmp/blender.tar.xz
fi
