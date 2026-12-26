class Tzero < Formula
  include Language::Python::Virtualenv

  desc "AST Codebase Context Architect, Token Reducer & Autonomous MCP Engine"
  homepage "https://tzero-indol.vercel.app"
  url "https://github.com/toprakahmetaydogmus/TZeroAlgorithm/releases/download/v12.4.5/tzero_mcp-12.4.5.tar.gz"
  sha256 "b6dfda6d07d592608dc158737002960d94b1f7b4eb3441559d9b143db82dff89"
  version "12.4.5"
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

