class Tzero < Formula
  include Language::Python::Virtualenv

  desc "AST Codebase Context Architect, Token Reducer & Autonomous MCP Engine"
  homepage "https://tzero-indol.vercel.app"
  url "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v13.4.6/tzero_mcp-13.4.6.tar.gz"
  sha256 "24eca726c781bc16de8a6d31b50d20fdf32016c1098e32867c305b89a7a8cf3c"
  version "13.4.6"
  license "AGPL-3.0-only"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    system "#{bin}/tzero", "--version"
    system "#{bin}/tzero", "--demo"
    system "#{bin}/tzero", "pc-fixer", "--dry-run"
  end
end

