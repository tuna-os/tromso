#!/usr/bin/env bash
# Boot an installed disk with Secure Boot on and check that the kernel loads
# its signed modules and refuses an unsigned one (step 4 of #516).
#
# Usage: secure-boot-test.sh <installed disk.qcow2>
#
# The key is made for this run. It signs each EFI binary on the boot
# partitions of the disk, and it is the PK, the KEK and the db of the VM. The
# test thus covers no shim, no MokManager and not the tunaOS key. It changes
# the disk. Needs root, KVM, OVMF, qemu-nbd, sbsigntool, virt-fw-vars and jq.
set -euo pipefail

SERIAL=/tmp/tromso-qemu-secureboot-serial.log
RESULTS=/tmp/tromso-qemu-secureboot-guest.log
PORT=2322
NBD=/dev/nbd0
LOADERS=0 KERNELS=0

# Print the little-endian number of $3 bytes at offset $2 of a file.
le_number() {
  od -An -tu"$3" --endian=little -j "$2" -N "$3" "$1" | tr -d ' '
}

# A UKI is a PE file of the systemd stub that holds its kernel in .linux.
is_uki() {
  local file=$1 header count size i
  header=$(le_number "$file" 60 4)
  count=$(le_number "$file" $((header + 6)) 2)
  size=$(le_number "$file" $((header + 20)) 2)
  for ((i = 0; i < ${count:-0}; i++)); do
    if [ "$(tail -c +$((header + 25 + size + i * 40)) "$file" | head -c 8 | tr -d '\0')" = .linux ]; then
      return 0
    fi
  done
  return 1
}

# Sign each PE binary below a mounted boot partition, and count the systemd-boot
# loaders and the Linux kernels among them. Both are known by their content.
sign_tree() {
  local tree=$1 key=$2 cert=$3 file signed
  signed=$(mktemp)
  find "$tree" -type f -printf 'file: %P (%s bytes)\n'
  while IFS= read -r -d '' file; do
    [ "$(head -c 2 "$file" | tr -d '\0')" = MZ ] || continue
    if grep -qa 'LoaderInfo: systemd-boot' "$file"; then LOADERS=$((LOADERS + 1)); fi
    # The x86 boot protocol puts HdrS at offset 0x202.
    if [ "$(tail -c +515 "$file" | head -c 4 | tr -d '\0')" = HdrS ] || is_uki "$file"; then
      KERNELS=$((KERNELS + 1))
    fi
    sbsign --key "$key" --cert "$cert" --output "$signed" "$file"
    cp "$signed" "$file"
    echo "signed: ${file#"$tree"/}"
  done < <(find "$tree" -type f -print0)
  rm -f "$signed"
}

# Print "node type" for the EFI system partition and XBOOTLDR of a disk. It
# reads the table from the device: udev may not know the partitions yet.
boot_partitions() {
  local disk=$1 table='' node type found=0
  for _ in $(seq 30); do
    table=$(sfdisk --json "$disk") && break
    sleep 1
  done
  if [ -z "$table" ]; then
    echo "ERROR: cannot read the partition table of $disk" >&2
    return 1
  fi
  sfdisk -l "$disk" >&2
  while read -r node type; do
    case ${type,,} in
      c12a7328-f81f-11d2-ba4b-00a0c93ec93b | bc13c2ff-59e6-4262-a352-b275fd6f7172) ;;
      *) continue ;;
    esac
    echo "$node $type"
    found=1
  done < <(jq -r '.partitiontable.partitions[]? | "\(.node) \(.type)"' <<<"$table")
  if [ "$found" -eq 0 ]; then
    echo "ERROR: $disk has no EFI system partition or XBOOTLDR partition" >&2
    return 1
  fi
}

check_signed() {
  if [ "$LOADERS" -eq 0 ] || [ "$KERNELS" -eq 0 ]; then
    echo "ERROR: signed $LOADERS systemd-boot loaders and $KERNELS kernels; both are necessary" >&2
    return 1
  fi
}

# Write a copy of an uncompressed module without its appended signature: the
# signature, 12 bytes that end in its length, and a 28-byte marker.
strip_signature() {
  local length
  [ "$(tail -c 28 "$1")" = '~Module signature appended~' ] || return 1
  length=$(tail -c 32 "$1" | head -c 4 | od -An -tu4 --endian=big | tr -d ' ')
  head -c "-$((length + 40))" "$1" >"$2"
}

# Runs in the guest, as root.
guest_checks() {
  set -euo pipefail
  local var=/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c
  local secureboot enforce module file loaded=() victim='' out
  uname -r
  cat /proc/cmdline
  secureboot=$(od -An -tu1 "$var" | awk '{print $NF}')
  echo "SecureBoot: $secureboot"
  [ "$secureboot" = 1 ]
  enforce=$(cat /sys/module/module/parameters/sig_enforce)
  echo "sig_enforce: $enforce"
  [ "$enforce" = Y ]
  lsmod
  [ "$(lsmod | wc -l)" -gt 1 ]

  # Drivers that need no device. Which of them are .ko depends on the kernel
  # config, so take the first three that are a file and not yet loaded.
  for module in dummy nbd zram veth vxlan wireguard btrfs udf isofs br_netfilter vcan \
    null_blk brd ifb nlmon tcp_htcp; do
    file=$(modinfo -n "$module" 2>/dev/null) || continue
    case $file in *.ko | *.ko.zst | *.ko.xz) ;; *) continue ;; esac
    [ ! -d "/sys/module/$module" ] || continue
    modprobe "$module"
    echo "loaded: $module ($file)"
    loaded+=("$module")
    [ "${#loaded[@]}" -lt 3 ] || break
  done
  [ "${#loaded[@]}" -ge 3 ]

  # Before the unsigned copy, which the kernel reports as rejected.
  if dmesg | grep -iE 'loading of .* is rejected|module verification failed|key was rejected|signature not signed with a trusted key'; then
    echo "ERROR: the kernel rejected or did not verify a module"
    return 1
  fi

  for module in "${loaded[@]}"; do
    if rmmod "$module"; then victim=$module; break; fi
  done
  [ -n "$victim" ]
  file=$(modinfo -n "$victim")
  case $file in
    *.zst) zstd -dcq "$file" >/tmp/signed.ko ;;
    *.xz) xz -dc "$file" >/tmp/signed.ko ;;
    *) cp "$file" /tmp/signed.ko ;;
  esac
  strip_signature /tmp/signed.ko /tmp/unsigned.ko
  if out=$(insmod /tmp/unsigned.ko 2>&1); then
    echo "ERROR: the unsigned copy of $victim loaded"
    return 1
  fi
  echo "unsigned $victim refused: $out"
  grep -qi 'key was rejected' <<<"$out"
}

main() {
  local disk=${1:?usage: secure-boot-test.sh DISK.qcow2}
  local code=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd vars=/usr/share/OVMF/OVMF_VARS_4M.fd
  local guid partitions part type credentials value smbios=()
  WORK=$(mktemp -d -p /var/tmp secure-boot.XXXXXX)
  QEMU_PID=
  cleanup() {
    local status=$?
    if [ -n "$QEMU_PID" ]; then
      kill "$QEMU_PID" 2>/dev/null || true
      wait "$QEMU_PID" 2>/dev/null || true
    fi
    umount "$WORK/mnt" 2>/dev/null || true
    qemu-nbd --disconnect "$NBD" >/dev/null 2>&1 || true
    if [ "$status" -ne 0 ] && [ -f "$SERIAL" ]; then
      echo "== end of the serial log"
      tail -80 "$SERIAL"
    fi
    rm -rf "$WORK"
  }
  trap cleanup EXIT

  echo "== sign the boot partitions with a throwaway key"
  openssl req -new -x509 -newkey rsa:2048 -nodes -sha256 -days 2 \
    -subj '/CN=Tromso Secure Boot test/' -keyout "$WORK/sb.key" -out "$WORK/sb.crt"
  modprobe nbd max_part=16
  qemu-nbd --connect="$NBD" "$disk"
  partitions=$(boot_partitions "$NBD")
  # Make the kernel create the partition nodes. The wait below reports a failure.
  partx -u "$NBD" || true
  udevadm settle
  mkdir "$WORK/mnt"
  while read -r part type; do
    for _ in $(seq 30); do
      [ ! -b "$part" ] || break
      sleep 1
    done
    if [ ! -b "$part" ]; then
      echo "ERROR: $part did not appear as a block device" >&2
      return 1
    fi
    echo "mounting $part (type $type)"
    mount "$part" "$WORK/mnt"
    sign_tree "$WORK/mnt" "$WORK/sb.key" "$WORK/sb.crt"
    umount "$WORK/mnt"
  done <<<"$partitions"
  check_signed
  qemu-nbd --disconnect "$NBD"
  # The server holds the write lock of the disk until it exits.
  for _ in $(seq 30); do
    pgrep -f "qemu-nbd --connect=$NBD" >/dev/null || break
    sleep 1
  done

  guid=$(cat /proc/sys/kernel/random/uuid)
  virt-fw-vars --input "$vars" --output "$WORK/vars.fd" \
    --set-pk "$guid" "$WORK/sb.crt" --add-kek "$guid" "$WORK/sb.crt" \
    --add-db "$guid" "$WORK/sb.crt" --secure-boot

  # An installed image ships sshd off and has no host keys.
  ssh-keygen -q -t ed25519 -N '' -f "$WORK/key"
  credentials=$(bash "$(dirname "${BASH_SOURCE[0]}")/signed-update-ssh-credentials.sh" "$WORK/key.pub")
  while read -r value; do smbios+=(-smbios "$value"); done <<<"$credentials"

  echo "== boot with Secure Boot on"
  rm -f "$SERIAL"
  qemu-system-x86_64 -machine q35,smm=on,accel=kvm -cpu host -m 6G -smp 4 \
    -global driver=cfi.pflash01,property=secure,value=on \
    -drive "if=pflash,format=raw,readonly=on,file=$code" \
    -drive "if=pflash,format=raw,file=$WORK/vars.fd" \
    -drive "file=$disk,format=qcow2,if=virtio" \
    -netdev "user,id=n,hostfwd=tcp:127.0.0.1:$PORT-:22" -device virtio-net-pci,netdev=n \
    "${smbios[@]}" -display none -serial "file:$SERIAL" &
  QEMU_PID=$!

  guest() {
    ssh -i "$WORK/key" -p "$PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
      -o LogLevel=ERROR -o ConnectTimeout=5 root@127.0.0.1 "$@"
  }
  for _ in $(seq 120); do
    guest true 2>/dev/null && break
    kill -0 "$QEMU_PID"
    sleep 5
  done
  guest true

  echo "== checks in the guest"
  { declare -f strip_signature guest_checks; echo guest_checks; } |
    guest bash -s 2>&1 | tee "$RESULTS"
  echo "secure-boot-test: pass"
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  main "$@"
fi
