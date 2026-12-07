# shellcheck shell=bash
# neofetch runs fastfetch. There is no `fastfetch` alias: plain fastfetch reads
# ~/.config/fastfetch first, then this image's /etc/xdg/fastfetch/config.jsonc.
# An alias with --config would hide a user's own config.
alias neofetch='fastfetch'
alias neowofetch='fastfetch'
