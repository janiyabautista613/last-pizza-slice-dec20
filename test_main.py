# SPDX-License-Identifier: MIT
import os, struct, subprocess, sys

def test_entry_png():
    subprocess.run([sys.executable, "main.py"], check=True)
    path = "/output/entry.png" if os.path.exists("/output/entry.png") else "entry.png"
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (1024, 1024)
    assert 10_000 < len(data) <= 1_048_576
    # not blank: plenty of distinct bytes / colours in the compressed stream
    assert len(set(data)) > 200

if __name__ == "__main__":
    test_entry_png()
    print("ok: 1024x1024 PNG within gate limits")
