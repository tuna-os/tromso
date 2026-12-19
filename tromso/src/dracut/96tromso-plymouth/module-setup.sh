#!/bin/bash
# Dracut module: override the default Plymouth theme symlink from text to
# the theme plymouthd.defaults selects (tunaos.toml branding.plymouth), and
# include that theme's files in the initramfs.
#
# The stock 50plymouth module in --no-hostonly mode only installs text +
# details themes.  This module runs later (priority 96 > 50) and:
#   1. Installs the selected theme's files
#   2. Points default.plymouth at <theme>/<theme>.plymouth
#
# Together with `splash` on the kernel cmdline (in build-iso.sh) and the
# plymouth theme copied from tromso-ref (Containerfile stage 2),
# this gives the live ISO the same branded splash + graphical LUKS prompt as
# a bootc-installed system (tromso#84).

check() {
    return 0
}

depends() {
    echo plymouth
    return 0
}

install() {
    local theme theme_dir
    theme="$(sed -n 's/^Theme=//p' "$dracutsysrootdir/usr/share/plymouth/plymouthd.defaults" 2>/dev/null)"
    theme_dir="/usr/share/plymouth/themes/${theme}"
    if [[ -n "$theme" && -d "$dracutsysrootdir$theme_dir" ]]; then
        for f in "$dracutsysrootdir$theme_dir"/*; do
            [[ -f "$f" ]] || continue
            inst "$f"
        done
        # Override the text-theme symlink set by 50plymouth in non-hostonly mode
        rm -f "${initdir}/usr/share/plymouth/themes/default.plymouth"
        ln -sf "${theme}/${theme}.plymouth" "${initdir}/usr/share/plymouth/themes/default.plymouth"
    fi
}
