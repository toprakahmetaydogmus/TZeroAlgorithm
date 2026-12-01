class Tzero < Formula
  include Language::Python::Virtualenv

  desc "AST Codebase Context Architect, Token Reducer & Autonomous MCP Engine"
  homepage "https://tzero-indol.vercel.app"
  url "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.3.5/tzero_mcp-12.3.5.tar.gz"
  sha256 "a33c7b38735570bafeaede4cd3a73728f012b55d2e00b77b4fa45a6303cd96c6"
  version "12.3.5"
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

