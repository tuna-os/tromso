# vim: set ft=make :

alias upgrade := update

# Update system, flatpaks and homebrew packages all at once
update:
    #!/usr/bin/bash
    if systemctl is-active --quiet uupd.service; then
        echo "automatic updates are currently running, use \`journalctl -fexu uupd.service\` to see logs"
        exit 1
    fi
    # Stages the new image. It starts at the next reboot.
    sudo bootc upgrade || exit 1
    # Updates system Flatpaks
    if flatpak remotes | grep -q system; then
        flatpak update -y
    fi
    # Update user Flatpaks
    if flatpak remotes | grep -q user; then
        flatpak update --user -y
    fi
    # Guard Brew if the user does not own brew/doesn't exist
    if [[ -O /var/home/linuxbrew/.linuxbrew/bin/brew ]]; then
        # Upgrade will run brew update if needed
        /var/home/linuxbrew/.linuxbrew/bin/brew upgrade -y
    fi

alias auto-update := toggle-updates

# Turn automatic updates on or off
toggle-updates ACTION="prompt":
    #!/usr/bin/bash
    CURRENT_STATE="disabled"
    if systemctl is-enabled -q uupd.timer || systemctl is-enabled -q uupd-resume.timer; then
        CURRENT_STATE="enabled"
    fi

    echo "Automatic updates are currently ${CURRENT_STATE}"
    SELECTED_OPTION="$(gum choose --header="Toggle automatic updates?" "Enable" "Disable" "Cancel")"
    [[ "${SELECTED_OPTION}" == "Cancel" || "${SELECTED_OPTION}" == "" ]] && exit 0

    # uupd-resume.timer starts uupd after sleep, so it changes with uupd.timer.
    # It is not started here: that would run an update without a sleep.
    if [ "${SELECTED_OPTION}" == "Enable" ] ; then
        sudo systemctl enable uupd.timer uupd-resume.timer
        sudo systemctl start uupd.timer
        echo "Updates have been enabled"
    elif [ "${SELECTED_OPTION}" == "Disable" ] ; then
        sudo systemctl disable --now uupd.timer uupd-resume.timer
        echo "Updates have been disabled"
    fi
