#!/usr/bin/env bash
# Runs inside the Fedora build container against the unpacked Anaconda image.
set -euo pipefail

# The Atomic build image and Anaconda runtime use different RPM database paths.
test -s /installer/usr/lib/sysimage/rpm/rpmdb.sqlite
installer_rpm=(rpm --root /installer --dbpath /usr/lib/sysimage/rpm)
"${installer_rpm[@]}" -q filesystem

mapfile -t logos < <("${installer_rpm[@]}" -qa --qf '%{NAME}\n' |
    awk '/^fedora-logos($|-)|^fedora-remix-logos$/')
if ! "${installer_rpm[@]}" -q generic-logos; then
    dnf -y download --destdir /tmp generic-logos
    rpm --import "/etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-$(rpm -E %fedora)-primary"
    rpmkeys --checksig /tmp/generic-logos-*.rpm
    # The installer tree is already stripped by osbuild. Do not run package
    # scripts or host triggers against that minimal, offline runtime.
    if (( ${#logos[@]} )); then
        "${installer_rpm[@]}" -e --nodeps --noscripts --notriggers "${logos[@]}"
    fi
    "${installer_rpm[@]}" -U --nodeps --noscripts --notriggers /tmp/generic-logos-*.rpm
fi
"${installer_rpm[@]}" -q generic-logos
if "${installer_rpm[@]}" -qa --qf '%{NAME}\n' | grep -Ex 'fedora-logos(-.*)?|fedora-remix-logos'; then
    exit 1
fi
