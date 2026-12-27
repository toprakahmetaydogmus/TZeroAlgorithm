/**
 * T-Zero — Tek Kaynak TR/EN Sözlük Dosyası
 * Varsayılan dil: Türkçe (tr)
 * Not: Tüm "%95" ifadeleri "%95'e kadar" olarak ve ölçüm koşuluyla yazılır.
 */
(function () {
  window.TZERO_I18N = {
    tr: {
      heroEyebrow: "SİBER AKADEMİ · T-ZERO v12.4.7 · YEREL AST MOTORU",
      heroLead:
        "Gürültüden imzaya: tek dosyada, yalnızca imza modunda %95'e kadar daha az token — kodunuz bilgisayarınızdan çıkmaz.",
      heroCondition:
        "Ölçüm koşulu: tek dosya, yalnızca imza (ultra) modu; proje geneli dosya yapısına göre değişir.",
      navBenchmarks: "Ölçümler",
      navSandbox: "Canlı Alan",
      navMcp: "MCP Araçları",
      navSetup: "Kurulum",
      navPricing: "Lisans",
      pillar1Title: "AST Bağlam Sıkıştırma",
      pillar1Desc:
        "Döngü gövdelerini ve gürültüyü budar; tipli imzaları ve sözleşmeleri korur (tek dosya imza modunda %95'e kadar).",
      pillar2Title: "180.5 kB Rust/WASM Çekirdek",
      pillar2Desc:
        "Derlenmiş tzero_guard.wasm ile çevrimdışı Ed25519 doğrulama, saat geri alma koruması ve cihaz bağlama.",
      pillar3Title: "EnvCloak Sıfır-Sızıntı",
      pillar3Desc:
        "Yerel gizli anahtar taraması ve maskeli referanslar ile .env sırları LLM istemine gitmez.",
      pillar4Title: "Çoklu Katman T-1 → T-4",
      pillar4Desc:
        "T-1 dosya ağacından T-4 mimari sınırlarına kadar kademeli bağlam ve 28 yerel MCP araç işleyicisi.",
    },
    en: {
      heroEyebrow: "SIBER AKADEMI · T-ZERO v12.4.7 · LOCAL AST ENGINE",
      heroLead:
        "From noise to signature: up to 95% fewer tokens in single-file signature mode — your code never leaves your machine.",
      heroCondition:
        "Measurement condition: single file, signature-only (ultra) mode; varies by repository layout.",
      navBenchmarks: "Benchmarks",
      navSandbox: "Sandbox",
      navMcp: "MCP Tools",
      navSetup: "Setup",
      navPricing: "Pricing",
      pillar1Title: "AST Context Pruning",
      pillar1Desc:
        "Prunes loop bodies and boilerplate while keeping typed signatures and contracts (up to 95% in single-file signature mode).",
      pillar2Title: "180.5 kB Rust/WASM Core",
      pillar2Desc:
        "Compiled tzero_guard.wasm with offline Ed25519 verification, clock-rollback guard, and device binding.",
      pillar3Title: "EnvCloak Zero-Leak",
      pillar3Desc:
        "Local secret scanning and masked handles keep .env credentials out of every LLM prompt.",
      pillar4Title: "Layered T-1 → T-4 Context",
      pillar4Desc:
        "Progressive context from T-1 file topology to T-4 architectural boundaries across 28 local MCP tool handlers.",
    },
  };

  function applyLang(lang) {
    const dict = window.TZERO_I18N[lang] || window.TZERO_I18N.tr;
    document.documentElement.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key && dict[key]) {
        el.textContent = dict[key];
      }
    });
    document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
      const active = btn.getAttribute("data-lang-btn") === lang;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const saved = (function () {
      try {
        return localStorage.getItem("tzero_lang") || "tr";
      } catch (_) {
        return "tr";
      }
    })();
    applyLang(saved === "en" ? "en" : "tr");

    document.querySelectorAll("[data-lang-btn]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = btn.getAttribute("data-lang-btn") === "en" ? "en" : "tr";
        try {
          localStorage.setItem("tzero_lang", next);
        } catch (_) {}
        applyLang(next);
      });
    });
  });
})();
