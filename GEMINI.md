# TZeroAlgorithm - Antigravity Workspace Guide


## Temel Komutlar ve Testler

- **Tüm Testleri Çalıştırma (1094 Test, 100% Pass):**
  ```powershell
  python -m unittest discover tests -v
  ```
- **CLI Çalıştırma:**
  ```powershell
  tzero --help
  python tzero_v3.py --tree . --out tree.txt
  tzero share
  ```
- **Yapay Zeka ve Ajanlar İçin Proje İnceleme Rehberi:**
  - [AI_INSPECTION.md](file:///c:/Users/topra_n3vq63d/.gemini/antigravity-ide/scratch/TZeroAlgorithm/AI_INSPECTION.md)
  - [llms.txt](file:///c:/Users/topra_n3vq63d/.gemini/antigravity-ide/scratch/TZeroAlgorithm/llms.txt)
- **Masaüstü Arayüzü (GUI):**
  ```powershell
  tzero-gui
  ```
- **Web Karşılaştırma / Benchmark Sitesi:**
  ```powershell
  python benchmark-site\serve.py
  # http://localhost:8000
  ```
- **MCP Sunucusu:**
  - Dağıtım: `dist\TZeroMCP.exe`
  - Kaynak: `tzero_mcp.py`
  - Test: `python -m unittest tests.test_mcp`

---

## Güvenlik ve Kurallar

1. **%100 Ücretsiz:** Hiçbir harici ücretli API kullanılmaz; tüm AST, BM25 ve token hesaplama araçları yerel/çevrimdışı çalışır.
2. **Sıfır-Sızıntı (Zero-Leak):** Gizli anahtarlar, tokenlar veya kimlik bilgileri commit edilmez veya dışarı sızdırılmaz.
3. **CI/CD:** GitHub Actions testleri 6 matrix ortamında (Windows & Ubuntu x Python 3.10, 3.11, 3.12) sürekli yeşil kalmalıdır.
