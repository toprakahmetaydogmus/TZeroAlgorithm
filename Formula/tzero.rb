class Tzero < Formula
  include Language::Python::Virtualenv

  desc "Deterministic AST Context Compressor, 95% Token Reducer & 22-Tool MCP Server"
  homepage "https://github.com/toprakahmetaydogmus/TZeroAlgorithm"
  url "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v13.4.6/tzero_mcp-13.4.6.tar.gz"
  sha256 "c79da89b4d07fceed8e8a2cfd4218937cbcb96a7295301aad3c961ab430695ac"
  version "13.4.6"
  license "AGPL-3.0-only"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    system "#{bin}/tzero", "--version"
  end
end

