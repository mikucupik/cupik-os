#!/usr/bin/env bash
# Runs inside the Fedora build container against the unpacked Anaconda image.
set -euo pipefail

mapfile -t logos < <(rpm --root /installer -qa --qf '%{NAME}\n' |
    awk '/^fedora-logos($|-)|^fedora-remix-logos$/')
if (( ${#logos[@]} )); then
    dnf -y download --destdir /tmp generic-logos
    rpm --import "/etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-$(rpm -E %fedora)-primary"
    rpmkeys --checksig /tmp/generic-logos-*.rpm
    # The installer tree is already stripped by osbuild. Do not run package
    # scripts or host triggers against that minimal, offline runtime.
    rpm --root /installer -e --nodeps --noscripts --notriggers "${logos[@]}"
    rpm --root /installer -U --nodeps --noscripts --notriggers /tmp/generic-logos-*.rpm
fi
rpm --root /installer -q generic-logos
if rpm --root /installer -qa --qf '%{NAME}\n' | grep -Ex 'fedora-logos(-.*)?|fedora-remix-logos'; then
    exit 1
fi
