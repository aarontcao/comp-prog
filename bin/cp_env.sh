# Competitive programming shell environment (portable for zsh and bash).
# Source this file from ~/.zshrc, ~/.zsh_aliases, ~/.bashrc, or ~/.bash_aliases.

if [ -n "${ZSH_VERSION:-}" ]; then
    _cp_env_src="${(%):-%N}"
elif [ -n "${BASH_VERSION:-}" ]; then
    _cp_env_src="${BASH_SOURCE[0]}"
else
    _cp_env_src="$0"
fi

_cp_bin_dir="$(cd "$(dirname "$_cp_env_src")" && pwd -P)"
export CP_ROOT="$(cd "$_cp_bin_dir/.." && pwd -P)"
unset _cp_env_src _cp_bin_dir

case ":$PATH:" in
    *":$CP_ROOT/bin:"*) ;;
    *) export PATH="$CP_ROOT/bin:$PATH" ;;
esac

alias cpcd='cd "$CP_ROOT"'
alias rs='runsamples'
alias rsf='runsamples --fast'
alias cpr='cp_run'
alias cpc='cp_copy'
alias cph='cp_hash'
alias cpt='cp_troubleshoot'
