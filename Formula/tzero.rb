class Tzero < Formula
  include Language::Python::Virtualenv

  desc "Deterministic AST Context Compressor, 95% Token Reducer & 22-Tool MCP Server"
  homepage "https://github.com/toprakahmetaydogmus/TZeroAlgorithm"
  url "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v13.4.5/tzero_mcp-13.4.5.tar.gz"
  sha256 "24eca726c781bc16de8a6d31b50d20fdf32016c1098e32867c305b89a7a8cf3c"
  version "13.4.5"
  license "AGPL-3.0-only"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    system "#{bin}/tzero", "--version"
  end
end

