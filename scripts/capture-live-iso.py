#!/usr/bin/env python3
"""Exercise the CUPIK live session on a disposable QEMU guest."""
from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from PIL import Image

spec = importlib.util.spec_from_file_location("capture_iso", Path(__file__).with_name("capture-iso.py"))
capture_iso = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture_iso)


@contextmanager
def boot(iso, work, mode, log):
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    qmp = work / "qmp"
    disk = work / "test-disk.qcow2"
    subprocess.run(["qemu-img", "create", "-f", "qcow2", str(disk), "32G"], check=True)
    firmware = []
    machine = "q35"
    if mode == "uefi-secure":
        ovmf = Path("/usr/share/OVMF")
        variables = work / "vars.fd"
        shutil.copyfile(ovmf / "OVMF_VARS_4M.ms.fd", variables)
        machine += ",smm=on"
        firmware = [
            "-global", "driver=cfi.pflash01,property=secure,value=on",
            "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={ovmf / 'OVMF_CODE_4M.secboot.fd'}",
            "-drive", f"if=pflash,unit=1,format=raw,file={variables}",
        ]
    with log.open("w") as stream:
        vm = subprocess.Popen([
            "qemu-system-x86_64", "-machine", machine, "-accel", "kvm" if kvm else "tcg,thread=multi",
            "-cpu", "host" if kvm else "max", "-smp", "2", "-m", "4608",
            "-vga", "virtio", "-display", "none", "-serial", "none", "-nic", "none",
            "-qmp", f"unix:{qmp},server=on,wait=off", *firmware,
            "-boot", "order=d,menu=off", "-cdrom", str(iso),
            "-drive", f"file={disk},format=qcow2,if=virtio,snapshot=on",
        ], stdout=stream, stderr=subprocess.STDOUT)
        try:
            yield capture_iso.Monitor(qmp, vm)
        finally:
            vm.terminate()
            vm.wait(timeout=15)


def capture_desktop(monitor, frame, output):
    time.sleep(3)
    monitor.run("screendump", filename=str(frame))
    with Image.open(frame) as image:
        image.save(output)


def main():
    iso = Path(sys.argv[1]).resolve(strict=True)
    mode = sys.argv[2]
    output = Path(sys.argv[3]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    take = capture_iso.capture
    send = capture_iso.send
    enter = capture_iso.enter
    with tempfile.TemporaryDirectory(prefix="cupik-live-qa-") as directory:
        work = Path(directory)
        frame = work / "frame.ppm"
        with boot(iso, work, mode, output / "qemu.log") as monitor:
            take(monitor, frame, output / "01-menu.png", r"Try without installing|Kokeile asentamatta", 60)
            send(monitor, "home")
            send(monitor, "down")  # English
            send(monitor, "ret")
            take(monitor, frame, output / "03-trial-notice.png", r"This is a trial session|Windows drive", 600)
            send(monitor, "ret")
            capture_desktop(monitor, frame, output / "02-desktop.png")
            if mode == "uefi-secure":
                send(monitor, "alt-f2")
                time.sleep(2)
                enter(monitor, "ptyxis --hold -- mokutil --sb-state")
                take(monitor, frame, output / "06-secure-boot.png", r"SecureBoot enabled", 60)
                send(monitor, "alt-f4")
            send(monitor, "alt-f2")
            time.sleep(2)
            enter(monitor, "cupik-live-ui install")
            take(monitor, frame, output / "04-installer-launcher.png",
                 r"signing key is missing|signed CUPIK OS image|choose a drive", 100)
            send(monitor, "esc")
            send(monitor, "alt-f2")
            time.sleep(2)
            # Open upstream Anaconda as a UI test. The guest has no network
            # and its only disk is a disposable snapshot. Never start a write.
            enter(monitor, "liveinst")
            take(monitor, frame, output / "05-anaconda.png",
                 r"welcome to|installation summary|installation destination|what language", 480)
    (output / "last-frame.png").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
