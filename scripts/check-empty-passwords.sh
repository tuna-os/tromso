#!/usr/bin/env bash
# Fail when an account of the image has an empty password field: that is a
# login with no password (tuna-os/tromso#760).
#
# Usage: check-empty-passwords.sh ROOT   (as root: /etc/shadow has mode 0400)
# Exit 1: a finding. Exit 2: a file that every image has could not be read.
set -euo pipefail

root=${1:?usage: $0 ROOT}

for file in "$root/etc/passwd" "$root/etc/shadow"; do
    # A symlink would be read from the host, not from the image.
    if [ -L "$file" ] || [ ! -f "$file" ] || [ ! -r "$file" ]; then
        echo "::error::cannot read ${file#"$root"} of the image" >&2
        exit 2
    fi
    awk -F: -v name="${file#"$root"}" '
        $1 == "root" { root = 1 }
        NF > 1 && $2 == "" {
            print "::error::" name ": account with an empty password: " $1
            bad = 1
        }
        END {
            if (bad) exit 1
            if (!root) { print "::error::" name " has no root entry"; exit 2 }
        }' "$file" >&2
done
