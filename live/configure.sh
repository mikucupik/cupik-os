#!/usr/bin/env bash
set -euo pipefail

src=$(dirname -- "${BASH_SOURCE[0]}")
[[ "$INSTALL_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
[[ "$CUPIK_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-dev)?$ ]]
dnf -y install --setopt=install_weak_deps=False anaconda-live anaconda-gui gnome-shell-extension-dash-to-panel mokutil \
    glibc-langpack-pl glibc-langpack-en glibc-langpack-fi \
    langpacks-pl langpacks-en langpacks-fi libblockdev-btrfs libblockdev-lvm libblockdev-dm
dnf clean all
test -x /usr/bin/liveinst || test -x /usr/sbin/liveinst

# Anaconda requires a real /mnt with current systemd-tmpfiles.
if [[ -L /mnt ]]; then
    rm /mnt
    install -d /mnt
fi
useradd --create-home --comment 'Gość CUPIK' cupik-live
passwd -d cupik-live
install -d /etc/gdm /etc/xdg/autostart /etc/udev/rules.d /etc/polkit-1/rules.d /etc/anaconda/conf.d
cat > /etc/gdm/custom.conf <<'GDM'
[daemon]
AutomaticLoginEnable=True
AutomaticLogin=cupik-live
InitialSetupEnable=False
GDM
cat > /usr/share/glib-2.0/schemas/zz-cupik-live.gschema.override <<'GNOME'
[org.gnome.shell]
enabled-extensions=['dash-to-panel@jderose9.github.com']
welcome-dialog-last-shown-version='4294967295'
favorite-apps=['org.cupik.LiveInstall.desktop','org.cupik.Support.desktop','org.cupik.UpdateCheck.desktop','org.gnome.Nautilus.desktop']
[org.gnome.desktop.media-handling]
automount=false
automount-open=false
autorun-never=true
[org.gnome.desktop.privacy]
report-technical-problems=false
[org.gnome.desktop.session]
idle-delay=uint32 0
[org.gnome.settings-daemon.plugins.power]
sleep-inactive-ac-type='nothing'
sleep-inactive-battery-type='nothing'
GNOME
glib-compile-schemas /usr/share/glib-2.0/schemas
# The first-run banner would describe a package upgrade on every live boot.
panel_metadata=/usr/share/gnome-shell/extensions/dash-to-panel@jderose9.github.com/metadata.json
panel_version=$(python3 -c 'import json, sys; print(int(json.load(open(sys.argv[1]))["version"]))' "$panel_metadata")
install -d /etc/dconf/profile /etc/dconf/db/local.d
if [[ ! -e /etc/dconf/profile/user ]]; then
    printf '%s\n' user-db:user system-db:local > /etc/dconf/profile/user
elif ! grep -Fxq system-db:local /etc/dconf/profile/user; then
    printf '\nsystem-db:local\n' >> /etc/dconf/profile/user
fi
printf '[org/gnome/shell/extensions/dash-to-panel]\nextension-version=%s\nhide-overview-on-startup=true\n' \
    "$panel_version" > /etc/dconf/db/local.d/90-cupik-live-panel
dconf update
printf '%s\n' 'SUBSYSTEM=="block", ENV{ID_BUS}!="usb", ENV{UDISKS_IGNORE}="1"' > /etc/udev/rules.d/99-cupik-live-storage.rules
install -m 0644 "$src/installer.rules" /etc/polkit-1/rules.d/49-cupik-live-installer.rules
install -m 0644 "$src/org.cupik.LiveInstall.desktop" /usr/share/applications/
install -m 0644 "$src/cupik-live-notice.desktop" /etc/xdg/autostart/
install -m 0755 "$src/session-locale" -t /usr/libexec/
install -m 0755 "$src/cupik-live-ui" -t /usr/bin/
install -m 0644 "$src/cupik-live-locale.service" /usr/lib/systemd/system/
systemctl enable cupik-live-locale.service

# Prevent requests and setup intended for a persistent installation.
systemctl mask rpm-ostree-countme.service rpm-ostreed-automatic.timer \
    uupd.timer flatpak-preinstall.service flatpak-add-fedora-repos.service \
    tailscaled.service ublue-system-setup.service brew-setup.service \
    brew-update.timer brew-upgrade.timer greenboot-healthcheck.service
systemctl --global mask cupik-boot-health.timer cupik-audio-observe.timer \
    ublue-user-setup.service podman-auto-update.timer
rm -f /etc/xdg/autostart/org.gnome.Software.desktop
python3 - <<'FIREFOX'
import json
from pathlib import Path

path = Path("/etc/firefox/policies/policies.json")
path.parent.mkdir(parents=True, exist_ok=True)
data = json.loads(path.read_text()) if path.exists() else {}
data.setdefault("policies", {})["DisableTelemetry"] = True
path.write_text(json.dumps(data, indent=2) + "\n")
FIREFOX
sed -i -E 's/^[[:space:]]*countme[[:space:]]*=.*/countme=0/' /etc/yum.repos.d/*.repo
for tool in update-check support; do
    cat > "/usr/bin/cupik-$tool" <<'TOOL'
#!/usr/bin/bash
exec /usr/bin/cupik-live-ui installed-only
TOOL
done
# Installation reads the immutable digest. Future updates follow the signed version channel.
image=ghcr.io/mikucupik/cupik-os
if [[ ! -s /usr/share/cupik/trust/cosign.pub ]]; then
    python3 - <<'POLICY'
import json
from pathlib import Path

policy = Path("/etc/containers/policy.json")
data = json.loads(policy.read_text())
data.setdefault("transports", {}).setdefault("docker", {})["ghcr.io/mikucupik/cupik-os"] = [{"type": "reject"}]
policy.write_text(json.dumps(data, indent=2) + "\n")
POLICY
fi
printf '%s\n' "ostreecontainer --url=$image@$INSTALL_DIGEST --transport=registry" \
    '%post --erroronfail' \
    "bootc switch --mutate-in-place --enforce-container-sigpolicy --transport registry $image:$CUPIK_VERSION" \
    '%end' > /usr/share/anaconda/interactive-defaults.ks
cat > /etc/anaconda/conf.d/99-cupik-live.conf <<'ANACONDA'
[Localization]
use_geolocation = False
[User Interface]
custom_stylesheet = /usr/share/anaconda/pixmaps/cupik.css
ANACONDA
install -m 0644 "$src/anaconda.css" /usr/share/anaconda/pixmaps/cupik.css
install -m 0644 /usr/share/pixmaps/cupik-logo.png /usr/share/anaconda/pixmaps/sidebar-logo.png
