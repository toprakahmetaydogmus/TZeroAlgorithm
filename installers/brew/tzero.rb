class Tzero < Formula
  include Language::Python::Virtualenv

  desc "AST Codebase Context Architect, Token Reducer & Autonomous MCP Engine"
  homepage "https://tzero-indol.vercel.app"
  url "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.0/tzero_mcp-12.4.0.tar.gz"
  sha256 "6b4284d3898251130f96c72acb1b9574b2df9614abf1e52d7ffafec0c1c82d0d"
  version "12.4.0"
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

