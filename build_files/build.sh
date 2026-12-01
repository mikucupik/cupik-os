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

dnf -y install --setopt=install_weak_deps=False greenboot libnotify librsvg2-tools plymouth-plugin-script plymouth-scripts
if rpm -q greenboot-default-health-checks >/dev/null; then
    dnf -y remove --no-autoremove greenboot-default-health-checks
fi
for brand in fedora-logos fedora-remix-logos; do
    if rpm -q "$brand" >/dev/null; then
        dnf -y swap "$brand" generic-logos
    fi
done
mapfile -t split_logos < <(rpm -qa --qf '%{NAME}\n' | awk '/^fedora-logos-/ {print}')
if (( ${#split_logos[@]} )); then
    dnf -y remove --no-autoremove "${split_logos[@]}"
fi
dnf clean all
bash /ctx/branding/install.sh
if [[ -s /ctx/trust/cosign.pub ]]; then
    openssl pkey -pubin -in /ctx/trust/cosign.pub -noout
    python3 /ctx/trust/install.py /ctx/trust/cosign.pub
fi
