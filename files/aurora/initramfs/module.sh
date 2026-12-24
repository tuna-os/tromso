# shellcheck shell=bash
# shellcheck disable=SC2154  # kernelver comes from run-module.sh
# gnome-build-meta generate-initramfs module (sourced by run-module.sh), added
# by elements/aurora/initramfs-module.bst: what an Apple Silicon Mac needs
# before the root filesystem is mounted.

# The loader and admission scripts run these.
BINARIES=(
    bash
    sh
    env
    cp
    cpio
    find
    findmnt
    grep
    mkdir
    modprobe
    mount
    rm
    sha256sum
    touch
    tr
    udevadm
    umount
)

# nixos-aurora's initrd module set (modules/aurora.nix): storage, USB, the
# internal keyboard and the display, for the passphrase prompt. Names that are
# built into the kernel resolve to no file and are skipped.
MODULES_BY_NAME=(
    apple-mailbox apple_nvmem_spmi nvme_apple pinctrl-apple-gpio
    macsmc macsmc-power macsmc-input macsmc-hwmon macsmc-reboot
    i2c-pasemi-platform tps6598x sn201202x thunderbolt_apple apple-dart dwc3
    dwc3-apple dwc3-of-simple xhci-pci pcie-apple gpio_macsmc phy-apple-atc
    nvmem_apple_efuses spi-apple spi-hid-apple spi-hid-apple-of
    rtc-macsmc spmi-apple-controller apple-dockchannel dockchannel-hid
    apple-rtkit-helper usb-storage xhci-plat-hcd usbhid hid_generic hid-apple
    uas sd_mod vfat nls_cp437 nls_ascii nls_iso8859-1 aop mt7932-fullmac
    mt7932_bt_pcie apple-admac apple-pmp mux-apple-display-crossbar appledrm
)

install() {
    for b in "${BINARIES[@]}"; do
        install_file "/usr/bin/${b}"
    done

    for name in "${MODULES_BY_NAME[@]}"; do
        for path in $(modinfo -k "${kernelver}" -b /usr -n "${name}" 2>/dev/null); do
            case "${path}" in
                /*) install_file "${path}" ;;
            esac
        done
    done

    install_files \
        /usr/libexec/aurora/aurora-extract-vendor-firmware \
        /usr/libexec/aurora/aurora-load-vendor-firmware \
        /usr/libexec/aurora/aurora-peripheral-admission \
        /usr/lib/modprobe.d/aurora-blacklist.conf

    install_file /usr/lib/systemd/system/aurora-firmware-initrd.service
    install_file /usr/lib/systemd/system/initrd.target.wants/aurora-firmware-initrd.service
}
