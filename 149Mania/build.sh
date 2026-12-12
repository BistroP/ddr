#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root="$PWD"
source_dir="$root/build/stepmania-source"
native="$root/build/native"
revision=$(cat upstream/revision)
jobs=${JOBS:-6}
mkdir -p build

if [[ ! -f "$source_dir/.ready-$revision" ]]; then
    if [[ ! -d "$source_dir/.git" ]]; then
        git init -q "$source_dir"
        git -C "$source_dir" remote add origin https://github.com/stepmania/stepmania.git
    fi
    git -C "$source_dir" fetch --depth=1 "${STEPMANIA_SOURCE:-origin}" "$revision"
    git -C "$source_dir" checkout --detach "$revision"
    if [[ -n "${STEPMANIA_SOURCE:-}" ]]; then
        # Seed a clean, independent build from the pinned objects of a local checkout.
        git -C "$source_dir" config -f .gitmodules --get-regexp '^submodule\..*\.path$' |
        while read -r key path; do
            git -C "$source_dir" config "${key%.path}.url" "$STEPMANIA_SOURCE/$path"
        done
        git -C "$source_dir" -c protocol.file.allow=always submodule update --init --recursive --depth 1
    else
        git -C "$source_dir" submodule sync --recursive
        git -C "$source_dir" submodule update --init --recursive --depth 1 --jobs "$jobs"
    fi
    touch "$source_dir/.ready-$revision"
fi
[[ "$(git -C "$source_dir" rev-parse HEAD)" == "$revision" ]] || exit 1
python3 tools/overlay.py
if [[ ! -e "$native/CMakeCache.txt" || "$source_dir/.ready-$revision" -nt "$native/CMakeCache.txt" ]]; then
    cmake -S "$source_dir" -B "$native" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_OSX_ARCHITECTURES="$(uname -m)" \
        -DWITH_FFMPEG_JOBS="$jobs" -DWITH_CLUB_FANTASTIC=OFF
fi
cmake --build "$native" --target StepMania --parallel "$jobs"
python3 tools/package.py
