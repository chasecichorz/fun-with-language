{
  description = "Fun with Language: a talking word tool and word games, made for Sona";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      package = pkgs.callPackage ./package.nix { src = self; };
    in
    {
      packages.${system}.default = package;

      # The keyboard walk through every screen, on a hidden display inside
      # the build sandbox (tests/ui_test.py says what it keeps apart).
      checks.${system} = {
        unit = package;
        ui = pkgs.runCommand "fun-with-language-ui-test" {
          nativeBuildInputs = [ pkgs.xvfb-run pkgs.xorg.xorgserver pkgs.dbus pkgs.xdotool pkgs.python3 package ];
          FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
        } ''
          export HOME=$TMPDIR
          python3 ${./tests/ui_test.py} fun-with-language
          touch $out
        '';
      };
    };
}
