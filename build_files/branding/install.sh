#!/usr/bin/env bash
set -euo pipefail

src=/ctx/branding
install -d /usr/share/icons/hicolor/scalable/apps /usr/share/backgrounds/cupik \
    /usr/share/plymouth/themes/cupik /etc/dconf/profile /etc/dconf/db/gdm.d
install -m 0644 "$src/cupik.svg" /usr/share/icons/hicolor/scalable/apps/cupik.svg
install -m 0644 "$src/cupik.svg" /usr/share/pixmaps/cupik.svg
install -m 0644 "$src/cupik-wallpaper.svg" /usr/share/backgrounds/cupik/cupik.svg

for size in 48 128 256; do
    icon_dir="/usr/share/icons/hicolor/${size}x${size}/apps"
    install -d "$icon_dir"
    rsvg-convert -w "$size" -h "$size" "$src/cupik.svg" -o "$icon_dir/cupik.png"
done
cp /usr/share/icons/hicolor/256x256/apps/cupik.png /usr/share/pixmaps/cupik-logo.png
cp /usr/share/pixmaps/cupik-logo.png /usr/share/plymouth/themes/cupik/cupik.png
# Fedora's GNOME Control Center is compiled with these distributor paths.
for name in fedora_logo_med.png fedora_whitelogo_med.png; do
    ln -sf cupik-logo.png "/usr/share/pixmaps/$name"
done
rsvg-convert "$src/cupik-wallpaper.svg" -o /usr/share/backgrounds/cupik/cupik.png
install -m 0644 "$src/gnome-defaults" /usr/share/glib-2.0/schemas/99_cupik.gschema.override
glib-compile-schemas /usr/share/glib-2.0/schemas
if [[ ! -e /etc/dconf/profile/gdm ]]; then
    install -m 0644 "$src/gdm" /etc/dconf/profile/gdm
elif ! grep -Fxq system-db:gdm /etc/dconf/profile/gdm; then
    printf '\nsystem-db:gdm\n' >> /etc/dconf/profile/gdm
fi
install -m 0644 "$src/gdm-logo" /etc/dconf/db/gdm.d/90-cupik
dconf update

install -m 0644 "$src"/cupik.{plymouth,script} /usr/share/plymouth/themes/cupik/
plymouth-set-default-theme cupik
# OSTree provides /var/roothome at boot, but dracut resolves /root while
# assembling the initramfs in the container.
if [[ -L /root && ! -e /root ]]; then
    install -d -m 0700 /var/roothome
    trap 'rmdir /var/roothome' EXIT
fi
initramfs_built=0
for module_dir in /usr/lib/modules/*; do
    [[ -e "$module_dir/initramfs.img" ]] || continue
    kernel="${module_dir##*/}"
    gpu_driver=()
    if modinfo -k "$kernel" virtio_gpu >/dev/null 2>&1; then
        gpu_driver=(--force-drivers virtio_gpu)
    fi
    DRACUT_NO_XATTR=1 dracut --no-hostonly --kver "$kernel" --reproducible \
        --add "ostree plymouth" "${gpu_driver[@]}" --force "$module_dir/initramfs.img"
    chmod 0600 "$module_dir/initramfs.img"
    initramfs_built=1
    lsinitrd "$module_dir/initramfs.img" | grep 'themes/cupik/cupik.plymouth' >/dev/null
done
test "$initramfs_built" -eq 1
