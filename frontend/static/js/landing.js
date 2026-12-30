document.addEventListener("DOMContentLoaded", () => {
  const nav = document.getElementById("siteNav");
  const toggle = document.getElementById("navMobileToggle");
  if (nav && toggle) {
    toggle.addEventListener("click", () => {
      nav.classList.toggle("open");
    });
    nav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => nav.classList.remove("open"));
    });
  }

  // Show/Hide password toggles on Login & Register
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.textContent = isHidden ? "Sembunyi" : "Lihat";
    });
  });

  // Live password validation indicator on Register page
  const pw1 = document.getElementById("id_password1");
  const pw2 = document.getElementById("id_password2");
  const chkLen = document.getElementById("chkLen");
  const chkMix = document.getElementById("chkMix");
  const chkMatch = document.getElementById("chkMatch");

  if (pw1 && pw2 && chkLen && chkMix && chkMatch) {
    const updateChecks = () => {
      const v1 = pw1.value || "";
      const v2 = pw2.value || "";
      chkLen.classList.toggle("ok", v1.length >= 8);
      chkMix.classList.toggle("ok", v1.length > 0 && !/^\d+$/.test(v1));
      chkMatch.classList.toggle("ok", v1.length > 0 && v1 === v2);
    };
    pw1.addEventListener("input", updateChecks);
    pw2.addEventListener("input", updateChecks);
  }
});
