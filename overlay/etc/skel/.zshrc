# TahoeOS 26 Zsh config
export LANG=en_US.UTF-8
export EDITOR=kate
HISTFILE=~/.zsh_history
HISTSIZE=5000
SAVEHIST=5000
setopt HIST_IGNORE_DUPS SHARE_HISTORY AUTO_CD

alias ll='ls -lah --color=auto'
alias la='ls -A --color=auto'
alias l='ls -CF --color=auto'
alias about='tahoe-about'
alias cc='tahoe-control-center'
alias spot='tahoe-spotlight'

if [ -f /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh ]; then
  source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
fi
if [ -f /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ]; then
  source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh
fi
if command -v starship >/dev/null 2>&1; then
  eval "$(starship init zsh)"
fi

if [[ -o interactive ]] && command -v fastfetch >/dev/null 2>&1 && [[ -z "${TAHOE_SHOWN_FF:-}" ]]; then
  export TAHOE_SHOWN_FF=1
  fastfetch
fi
