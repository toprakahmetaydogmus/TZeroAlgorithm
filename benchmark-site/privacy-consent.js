/**
 * T-Zero Privacy Consent Manager (WCAG 2.2 AA)
 * - Equal-sized, equal-visibility Accept ("Kabul et") and Reject ("Reddet") buttons.
 * - Zero pre-checked boxes; scrolling never counts as consent.
 * - Rejecting leaves the entire site fully usable with zero tracking requests.
 * - Records: timestamp, policy version, language, choice.
 * - Includes an accessible "Animasyonu durdur" / "Pause animation" control.
 */
(function () {
  const CONSENT_KEY = "tzero_consent_v1";
  const POLICY_VERSION = "2026-12-29";
  window.TZERO_ANIMATION_PAUSED = false;

  function getLang() {
    return (document.documentElement.lang || "tr").toLowerCase().startsWith("en") ? "en" : "tr";
  }

  function readConsent() {
    try {
      const raw = localStorage.getItem(CONSENT_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : null;
    } catch (_) {
      return null;
    }
  }

  function saveConsent(optionalAccepted) {
    const record = {
      version: POLICY_VERSION,
      timestamp: new Date().toISOString(),
      lang: getLang(),
      necessary: true,
      optional: Boolean(optionalAccepted),
    };
    try {
      localStorage.setItem(CONSENT_KEY, JSON.stringify(record));
    } catch (_) {}
    window.dispatchEvent(new CustomEvent("tzero:consent", { detail: record }));
    return record;
  }

  function buildPanel() {
    const existing = document.getElementById("tz-consent-panel");
    if (existing) return existing;

    const isEn = getLang() === "en";
    const panel = document.createElement("div");
    panel.id = "tz-consent-panel";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-modal", "false");
    panel.setAttribute("aria-label", isEn ? "Privacy preferences" : "Gizlilik tercihleri");
    panel.style.cssText = [
      "position:fixed",
      "left:16px",
      "right:16px",
      "bottom:16px",
      "max-width:680px",
      "margin:0 auto",
      "padding:18px 20px",
      "background:#0e0e0e",
      "color:#f2f2f0",
      "border:1px solid rgba(242,242,240,0.2)",
      "border-radius:14px",
      "box-shadow:0 20px 60px rgba(0,0,0,0.65)",
      "z-index:9999",
      "font-size:14px",
      "line-height:1.5",
    ].join(";");

    panel.innerHTML =
      '<div style="margin-bottom:10px;font-weight:600;color:#f2f2f0;">' +
      (isEn ? "Privacy Preferences" : "Gizlilik Tercihleri") +
      "</div>" +
      '<p style="margin:0 0 12px;color:#b8b8b8;font-size:13px;">' +
      (isEn
        ? 'No tracking scripts or marketing cookies are loaded before your choice. Essential storage is only used to remember your preference. See <a href="/privacy" style="color:#f2f2f0;text-decoration:underline;">Privacy</a> and <a href="/cookies" style="color:#f2f2f0;text-decoration:underline;">Cookies</a>.'
        : 'Seçiminizden önce zorunlu olmayan script, çerez veya dış takip isteği çalışmaz. Zorunlu depolama yalnızca tercihinizi hatırlamak için kullanılır. <a href="/kvkk" style="color:#f2f2f0;text-decoration:underline;">KVKK</a>, <a href="/privacy" style="color:#f2f2f0;text-decoration:underline;">Gizlilik</a> ve <a href="/cookies" style="color:#f2f2f0;text-decoration:underline;">Çerez</a> sayfalarını inceleyebilirsiniz.') +
      "</p>" +
      '<div id="tz-consent-settings" style="display:none;margin:0 0 12px;padding:10px 12px;border-radius:8px;background:#1c1c1c;border:1px solid rgba(242,242,240,0.12);">' +
      '<label style="display:flex;align-items:center;gap:8px;font-size:13px;color:#f2f2f0;cursor:pointer;">' +
      '<input type="checkbox" id="tz-opt-check" /> ' +
      (isEn ? "Optional preferences (not required)" : "İsteğe bağlı tercihler (zorunlu değildir)") +
      "</label></div>" +
      '<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;">' +
      '<button type="button" id="tz-btn-accept" style="flex:1 1 130px;padding:10px 14px;border-radius:8px;border:1px solid #f2f2f0;background:#f2f2f0;color:#050505;font-weight:600;cursor:pointer;font-size:13px;">' +
      (isEn ? "Accept" : "Kabul et") +
      "</button>" +
      '<button type="button" id="tz-btn-reject" style="flex:1 1 130px;padding:10px 14px;border-radius:8px;border:1px solid #f2f2f0;background:#050505;color:#f2f2f0;font-weight:600;cursor:pointer;font-size:13px;">' +
      (isEn ? "Reject" : "Reddet") +
      "</button>" +
      '<button type="button" id="tz-btn-settings" style="flex:0 1 auto;padding:10px 12px;border-radius:8px;border:1px solid rgba(242,242,240,0.28);background:transparent;color:#b8b8b8;font-weight:500;cursor:pointer;font-size:13px;">' +
      (isEn ? "Settings" : "Ayarlar") +
      "</button>" +
      "</div>";

    document.body.appendChild(panel);

    const optCheck = panel.querySelector("#tz-opt-check");
    const settingsBox = panel.querySelector("#tz-consent-settings");
    panel.querySelector("#tz-btn-accept").addEventListener("click", () => {
      saveConsent(true);
      panel.remove();
    });
    panel.querySelector("#tz-btn-reject").addEventListener("click", () => {
      saveConsent(false);
      panel.remove();
    });
    panel.querySelector("#tz-btn-settings").addEventListener("click", () => {
      if (settingsBox.style.display === "none") {
        settingsBox.style.display = "block";
      } else {
        saveConsent(Boolean(optCheck && optCheck.checked));
        panel.remove();
      }
    });

    return panel;
  }

  window.openTZeroConsentPanel = function () {
    const old = document.getElementById("tz-consent-panel");
    if (old) old.remove();
    buildPanel();
  };

  function injectFooterLinksAndAnimToggle() {
    const footer = document.querySelector("footer") || document.body;
    if (document.getElementById("tz-legal-bar")) return;
    const bar = document.createElement("div");
    bar.id = "tz-legal-bar";
    bar.style.cssText =
      "display:flex;flex-wrap:wrap;gap:14px;justify-content:center;align-items:center;padding:18px 16px;font-size:12px;color:#b8b8b8;border-top:1px solid rgba(242,242,240,0.1);background:#050505;";
    bar.innerHTML =
      '<a href="/kvkk" style="color:#b8b8b8;text-decoration:underline;">KVKK Aydınlatma</a>' +
      '<a href="/privacy" style="color:#b8b8b8;text-decoration:underline;">Gizlilik / Privacy</a>' +
      '<a href="/cookies" style="color:#b8b8b8;text-decoration:underline;">Çerez / Cookies</a>' +
      '<a href="/terms" style="color:#b8b8b8;text-decoration:underline;">Koşullar / Terms</a>' +
      '<button type="button" id="tz-reopen-consent" style="background:none;border:1px solid rgba(242,242,240,0.28);color:#f2f2f0;border-radius:6px;padding:4px 10px;cursor:pointer;font-size:12px;">Gizlilik Tercihleri</button>' +
      '<button type="button" id="tz-toggle-anim" aria-pressed="false" style="background:none;border:1px solid rgba(242,242,240,0.28);color:#f2f2f0;border-radius:6px;padding:4px 10px;cursor:pointer;font-size:12px;">Animasyonu durdur</button>';
    footer.appendChild(bar);

    bar.querySelector("#tz-reopen-consent").addEventListener("click", () => {
      window.openTZeroConsentPanel();
    });
    const animBtn = bar.querySelector("#tz-toggle-anim");
    animBtn.addEventListener("click", () => {
      window.TZERO_ANIMATION_PAUSED = !window.TZERO_ANIMATION_PAUSED;
      animBtn.setAttribute("aria-pressed", String(window.TZERO_ANIMATION_PAUSED));
      animBtn.textContent = window.TZERO_ANIMATION_PAUSED ? "Animasyonu başlat" : "Animasyonu durdur";
      const canvas = document.getElementById("hero-canvas");
      if (canvas) {
        canvas.style.visibility = window.TZERO_ANIMATION_PAUSED ? "hidden" : "visible";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    injectFooterLinksAndAnimToggle();
    if (!readConsent()) {
      buildPanel();
    }
  });
})();
