"""Shared playback probe for the CUPIK sound utilities."""
import math
from pathlib import Path
import struct
import subprocess
import tempfile
import wave


def play_tone(sink=None):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.wav"
        with wave.open(str(path), "wb") as file:
            file.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            samples = (
                int(2200 * math.sin(2 * math.pi * 440 * i / 16000)
                    * min(1, i / 800, (15999 - i) / 800))
                for i in range(16000)
            )
            file.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))
        command = ["paplay"]
        if sink:
            command.extend(("--device", sink))
        return subprocess.run([*command, str(path)], capture_output=True, timeout=8).returncode == 0
