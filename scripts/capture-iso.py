#!/usr/bin/env python3
"""Capture actual installer and installed desktop frames in disposable VMs."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
from threading import Thread
import tempfile
import time

from PIL import Image


class Monitor:
    def __init__(self, path, emulator):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.settimeout(8)
        deadline = time.monotonic() + 30
        while True:
            try:
                self.socket.connect(str(path))
                break
            except (FileNotFoundError, ConnectionRefusedError):
                if emulator.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
        self.stream = self.socket.makefile("rwb")
        json.loads(self.stream.readline())
        self.run("qmp_capabilities")

    def run(self, command, **arguments):
        self.stream.write(json.dumps({"execute": command, "arguments": arguments}).encode() + b"\n")
        self.stream.flush()
        while True:
            answer = json.loads(self.stream.readline())
            if "return" in answer:
                return answer["return"]
            if "error" in answer:
                raise RuntimeError(answer["error"])


def capture(monitor, frame, output, pattern, seconds, *, center=False):
    deadline = time.monotonic() + seconds
    text = ""
    while time.monotonic() < deadline:
        try:
            monitor.run("screendump", filename=str(frame))
        except RuntimeError:
            time.sleep(2)
            continue
        ocr_frame = frame
        with Image.open(frame) as image:
            image.save(output.parent / "last-frame.png")
            if center:
                width, height = image.size
                ocr_frame = frame.with_name("ocr.png")
                image.crop((width // 8, height // 8, width * 7 // 8, height * 7 // 8)).resize(
                    (width * 3 // 2, height * 3 // 2)).save(ocr_frame)
        try:
            text = subprocess.run(
                ["tesseract", str(ocr_frame), "stdout", "--psm", "6" if center else "11"],
                capture_output=True, text=True, timeout=15, check=True,
                env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            ).stdout
        except subprocess.TimeoutExpired:
            time.sleep(2)
            continue
        if re.search(pattern, text, re.I):
            with Image.open(frame) as image:
                image.save(output)
            print(f"{output.name}: {text.strip()}", flush=True)
            return
        time.sleep(2)
    raise RuntimeError(f"Screen was not recognized: {output.name}. Latest OCR: {text!r}")


@contextmanager
def boot(work, log, *args):
    monitor_path = work / "qmp"
    monitor_path.unlink(missing_ok=True)
    kvm = Path("/dev/kvm").exists()
    code = Path("/usr/share/OVMF/OVMF_CODE_4M.fd")
    variables = work / "OVMF_VARS.fd"
    shutil.copyfile("/usr/share/OVMF/OVMF_VARS_4M.fd", variables)
    with log.open("w") as stream:
        emulator = subprocess.Popen([
            "qemu-system-x86_64", "-machine", "q35", "-accel",
            "kvm" if kvm else "tcg,thread=multi",
            "-cpu", "host" if kvm else "max", "-smp", "2", "-m", "4096",
            "-vga", "virtio",
            "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={code}",
            "-drive", f"if=pflash,unit=1,format=raw,file={variables}",
            "-display", "none", "-qmp", f"unix:{monitor_path},server=on,wait=off",
            *args,
        ], stdout=stream, stderr=subprocess.STDOUT)
        try:
            yield emulator, Monitor(monitor_path, emulator)
        except ConnectionError as error:
            raise RuntimeError(log.read_text(errors="replace")) from error
        finally:
            emulator.terminate()
            emulator.wait(timeout=15)


def send(monitor, key):
    monitor.run("human-monitor-command", **{"command-line": f"sendkey {key}"})
    time.sleep(0.13)


def enter(monitor, string):
    keys = {" ": "spc", "-": "minus"}
    for char in string:
        send(monitor, keys.get(char, char))
    send(monitor, "ret")


def install_to_vm(iso, work, output):
    # This file is served only to a disposable VM with a single new virtual disk.
    kickstart = work / "qa.ks"
    kickstart.write_text("""%include /run/install/repo/osbuild.ks
lang en_US.UTF-8
keyboard us
timezone UTC --utc
firstboot --disable
rootpw --lock
user --name=cupikqa --gecos="CUPIK QA" --password=testonly
ignoredisk --only-use=vda
zerombr
clearpart --all --initlabel --drives=vda
autopart --type=btrfs --noswap
network --bootproto=dhcp --device=link --activate --onboot=on
shutdown
%post --erroronfail
home=$(getent passwd cupikqa | cut -d: -f6)
install -d -o cupikqa -g cupikqa "$home/.config"
printf 'yes\n' > "$home/.config/gnome-initial-setup-done"
chown cupikqa:cupikqa "$home/.config/gnome-initial-setup-done"
cat > /etc/systemd/system/cupik-qa-boot-report.service <<'UNIT'
[Unit]
After=multi-user.target
[Service]
Type=oneshot
StandardOutput=tty
StandardError=inherit
TTYPath=/dev/ttyS0
ExecStart=/usr/bin/cat /proc/cmdline
ExecStart=-/usr/bin/journalctl --no-pager -b -u plymouth-start.service -u greenboot-healthcheck.service
[Install]
WantedBy=graphical.target
UNIT
systemctl enable cupik-qa-boot-report.service
%end
%post --nochroot --erroronfail
printf 'CUPIK QA installation complete\\n' > /dev/ttyS0
%end
""")
    for item in ("vmlinuz", "initrd.img"):
        subprocess.run(["xorriso", "-osirrox", "on", "-indev", str(iso),
                        "-extract", f"/images/pxeboot/{item}", str(work / item)], check=True)
    disk = work / "installed.qcow2"
    subprocess.run(["qemu-img", "create", "-f", "qcow2", str(disk), "48G"], check=True)
    drive = ("-drive", f"file={disk},format=qcow2,if=virtio")
    handler = partial(SimpleHTTPRequestHandler, directory=work)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        try:
            with boot(work, output / "install.log", "-cdrom", str(iso), *drive,
                      "-nic", "user,model=virtio-net-pci", "-kernel", str(work / "vmlinuz"),
                      "-initrd", str(work / "initrd.img"), "-serial", "stdio", "-append",
                      f"inst.stage2=hd:LABEL=CUPIK-OS-DEV inst.ks=http://10.0.2.2:{port}/qa.ks ip=dhcp rd.neednet=1 inst.cmdline") as (vm, _):
                if vm.wait(timeout=1000):
                    raise RuntimeError("The test installation did not shut down cleanly")
        finally:
            server.shutdown()
    if "CUPIK QA installation complete" not in (output / "install.log").read_text(errors="replace"):
        raise RuntimeError("Anaconda did not confirm the test installation")
    return drive


def installed_screens(work, output, drive, frame):
    with boot(work, output / "installed.log", *drive, "-boot", "order=c",
              "-nic", "user,model=virtio-net-pci", "-serial", "stdio") as (_, monitor):
        # Record early frames for visual identification of Plymouth. Frames before
        # and after it are intentionally not labelled as the splash screen.
        boot_frames = output / "boot-frames"
        boot_frames.mkdir()
        last = None
        for index in range(70):
            try:
                monitor.run("screendump", filename=str(frame))
            except RuntimeError:
                time.sleep(0.5)
                continue
            with Image.open(frame) as image:
                thumbnail = image.resize((64, 48))
                compact = thumbnail.tobytes()
                if compact != last and max(high for _, high in thumbnail.getextrema()) >= 12:
                    image.save(boot_frames / f"{index:02}.png")
                last = compact
            time.sleep(0.5)
        capture(monitor, frame, output / "03-gdm.png", r"CUPIK\s*QA|not listed", 180)
        send(monitor, "ret")
        time.sleep(1)
        enter(monitor, "testonly")
        time.sleep(25)
        # GNOME focuses Skip in its first-session tour dialog.
        send(monitor, "ret")
        send(monitor, "esc")
        time.sleep(3)
        monitor.run("screendump", filename=str(frame))
        with Image.open(frame) as image:
            image.save(output / "04-wallpaper.png")
        send(monitor, "alt-f2")
        time.sleep(1)
        enter(monitor, "gnome-control-center system about")
        capture(monitor, frame, output / "05-about.png",
                r"system details|operating system|hardware model|os name|firmware version",
                90, center=True)


def main():
    iso = Path(sys.argv[1]).resolve(strict=True)
    output = Path(sys.argv[2]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cupik-qa-", dir="/tmp") as name:
        work = Path(name)
        frame = work / "frame.ppm"
        with boot(work, output / "qemu.log", "-cdrom", str(iso), "-boot", "order=d",
                  "-nic", "none", "-serial", "none") as (_, monitor):
            capture(monitor, frame, output / "01-boot-menu.png",
                    r"test this media|troubleshooting", 90)
            send(monitor, "home")
            send(monitor, "ret")
            capture(monitor, frame, output / "02-anaconda.png",
                    r"welcome to|installation summary|installation destination|what language", 600)
        installed_screens(work, output, install_to_vm(iso, work, output), frame)
        (output / "last-frame.png").unlink()


if __name__ == "__main__":
    main()
