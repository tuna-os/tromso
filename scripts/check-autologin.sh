#!/usr/bin/env bash
# Fail when the image logs a user in without a password: SDDM, a getty, or a
# member of the nopasswdlogin group (tuna-os/tromso#760).
#
# Usage: check-autologin.sh ROOT   (as root)
# Exit 1: a finding. Exit 2: a file that every image has could not be read, or
# the image ships a display manager whose settings this script does not know.
set -euo pipefail

root=${1:?usage: $0 ROOT}
units=usr/lib/systemd/system

die() {
    echo "::error::$1" >&2
    exit 2
}

# The link in /etc wins over the one in /usr.
manager=$(readlink "$root/etc/systemd/system/display-manager.service" ||
    readlink "$root/$units/display-manager.service") ||
    die "the image has no display-manager.service link"
[ "${manager##*/}" = sddm.service ] ||
    die "the display manager is ${manager##*/}: add its automatic login settings to $0"

files=("$root/etc/group" "$root/$units/sddm.service" "$root/$units/getty@.service")

# Every place that SDDM reads (ConfigReader.cpp). It reads each file in the
# drop-in directories, whatever its name is. The image always has a drop-in in
# /etc/sddm.conf.d (elements/tromso/system-config.bst).
sddm=$(find "$root/etc/sddm.conf.d" ! -type d) || die "cannot read /etc/sddm.conf.d of the image"
[ -n "$sddm" ] || die "/etc/sddm.conf.d of the image has no files"
for path in "$root/etc/sddm.conf" "$root/usr/lib/sddm/sddm.conf.d"; do
    if [ -e "$path" ] || [ -L "$path" ]; then
        more=$(find "$path" ! -type d) || die "cannot read ${path#"$root"} of the image"
        sddm+=$'\n'$more
    fi
done

# Units and drop-ins. grep -r skips symlinks, which can point outside ROOT, and
# exits 2 when it cannot read a file.
unit_dirs=("$root/$units")
[ ! -d "$root/etc/systemd/system" ] || unit_dirs+=("$root/etc/systemd/system")
gettys=$(grep -rlE -e 'agetty|--autologin' "${unit_dirs[@]}") || die "cannot read the getty units of the image"

while IFS= read -r file; do
    [ -z "$file" ] || files+=("$file")
done <<<"$sddm"$'\n'"$gettys"
for file in "${files[@]}"; do
    # A symlink would be read from the host, not from the image.
    if [ -L "$file" ] || [ ! -f "$file" ] || [ ! -r "$file" ]; then
        die "cannot read ${file#"$root"} of the image"
    fi
done

bad=0
awk -v prefix="${#root}" '
    function fail() {
        print "::error::" name ": login without a password: " $0
        bad = 1
    }
    FNR == 1 { name = substr(FILENAME, prefix + 1); section = ""; joined = "" }
    /^[[:space:]]*[#;]/ { next }
    name == "/etc/group" {
        if ($0 ~ /^nopasswdlogin:[^:]*:[^:]*:./) fail()
        next
    }
    name ~ /sddm\.conf/ {
        if ($0 ~ /^[[:space:]]*\[/) section = tolower($0)
        else if (section ~ /\[autologin\]/ && $0 ~ /^[[:space:]]*User[[:space:]]*=[[:space:]]*[^#[:space:]]/) fail()
        next
    }
    # A "\" at the end of a unit line joins it to the next one.
    /\\$/ { joined = joined substr($0, 1, length($0) - 1) " "; next }
    {
        $0 = joined $0
        joined = ""
        if ($0 ~ /--autologin/ || $0 ~ /agetty.*[[:space:]]-a/) fail()
    }
    END { exit bad }
' "${files[@]}" >&2 || bad=$?

# The getty units import agetty.* credentials; this one is an automatic login.
for dir in etc usr/lib; do
    for store in credstore credstore.encrypted; do
        [ -d "$root/$dir/$store" ] || continue
        found=$(find "$root/$dir/$store" -name '*agetty.autologin') || die "cannot read /$dir/$store of the image"
        if [ -n "$found" ]; then
            echo "::error::login without a password: ${found#"$root"}" >&2
            bad=1
        fi
    done
done
exit "$bad"
