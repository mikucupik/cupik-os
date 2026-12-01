#!/usr/bin/env bash
set -euo pipefail

if [[ -n ${ZENITY_RPM_URL:-} ]]; then
    rpm -q python3 pulseaudio-utils flatpak
    rpm --import "/etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-$(rpm -E %fedora)-primary"
    curl --fail --silent --show-error --location --retry 3 "$ZENITY_RPM_URL" -o /tmp/cupik-zenity.rpm
    rpmkeys --checksig /tmp/cupik-zenity.rpm
    rpm -U /tmp/cupik-zenity.rpm
else
    dnf -y install zenity python3 pulseaudio-utils flatpak
    dnf clean all
fi
