#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
c++ -std=c++17 -Wall -Wextra -Werror -Isrc tests/round.cpp -o build/round-tests
./build/round-tests
if [[ "${1:-}" == --gameplay ]]; then
    if pgrep -f "^$PWD/build/149Mania.app/Contents/MacOS/StepMania( |$)" >/dev/null; then
        echo "Quit DDRobots before running the gameplay test." >&2
        exit 1
    fi
    ./build.sh
    echo "Running the game test with app-local keys. It will exit automatically."
    open -g -n -W "$PWD/build/149Mania.app" --args --mania-smoke
    cp "$HOME/Library/Logs/149Mania/log.txt" build/gameplay.log
    python3 tests/verify_gameplay.py build/gameplay.log
fi
