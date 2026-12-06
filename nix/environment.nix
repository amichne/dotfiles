# Variables every Zsh needs from the system: the pinned JDK and the root of the
# two named Zsh plugins. nix-darwin exports them from /etc/zshenv on macOS;
# Home Manager writes them to ~/.config/zsh/environment.zsh on Linux.
{ pkgs }:
{
  # The pinned JDK for Gradle and Kotlin; a project's mise.toml can still override it.
  JAVA_HOME = "${pkgs.temurin-bin-25.home}";
  # .zshrc reads both plugins from this root before any other location.
  ZSH_PLUGIN_ROOT = "${pkgs.linkFarm "zsh-plugins" [
    {
      name = "zsh-autosuggestions";
      path = "${pkgs.zsh-autosuggestions}/share/zsh-autosuggestions";
    }
    {
      name = "zsh-syntax-highlighting";
      path = "${pkgs.zsh-syntax-highlighting}/share/zsh-syntax-highlighting";
    }
  ]}";
}
