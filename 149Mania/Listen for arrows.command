#!/bin/zsh
cd -- "${0:A:h}" || exit 1

for interpreter in python3 /opt/anaconda3/bin/python3; do
    if "$interpreter" -c 'import websockets.legacy.server' 2>/dev/null; then
        exec "$interpreter" receiver.py
    fi
done
echo "The receiver needs Python with websockets. Install websockets==12.0 in your Python environment and run receiver.py."
exit 1
