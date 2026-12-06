# Fixture identity for the Linux Home Manager build. It is never activated;
# the flake replaces `platform` with each Linux system it checks.
{
  user = "ci";
  home = "/home/ci";
  platform = "x86_64-linux";
  development = true;
}
