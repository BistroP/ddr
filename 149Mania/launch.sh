#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ -x build/149Mania.app/Contents/MacOS/StepMania ]] || ./build.sh
open "$PWD/build/149Mania.app"
