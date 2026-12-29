#!/usr/bin/env bash
# Fail when a sudo rule of the image needs no password, or when the wheel group
# has no rule: an administrator could then not use sudo at all
# (tuna-os/tromso#475, tuna-os/tromso#760).
#
# Usage: check-sudo-rules.sh ROOT   (as root: the rules can have mode 0600)
# Exit 1: a finding. Exit 2: a file that every image has could not be read.
set -euo pipefail

root=${1:?usage: $0 ROOT}

files=("$root/etc/sudoers")
# The image ships sudo-rs, which reads this file in place of /etc/sudoers.
if [ -e "$root/etc/sudoers-rs" ] || [ -L "$root/etc/sudoers-rs" ]; then
    files+=("$root/etc/sudoers-rs")
fi
rules=$(find "$root/etc/sudoers.d" ! -type d) || exit 2
if [ -z "$rules" ]; then
    echo "::error::/etc/sudoers.d of the image has no files" >&2
    exit 2
fi
mapfile -t -O "${#files[@]}" files <<<"$rules"

for file in "${files[@]}"; do
    # A symlink would be read from the host, not from the image.
    if [ -L "$file" ] || [ ! -f "$file" ] || [ ! -r "$file" ]; then
        echo "::error::cannot read ${file#"$root"} of the image" >&2
        exit 2
    fi
done

awk -v prefix="${#root}" '
    # "#" and digits is a user ID, not a comment.
    /^[[:space:]]*#([^0-9]|$)/ { next }
    /NOPASSWD|![[:space:]]*authenticate/ {
        print "::error::" substr(FILENAME, prefix + 1) ": sudo rule with no password: " $0
        bad = 1
    }
    /^[[:space:]]*%wheel[[:space:]]/ { wheel = 1 }
    END {
        if (!wheel) { print "::error::the wheel group has no sudo rule"; bad = 1 }
        exit bad
    }' "${files[@]}" >&2
