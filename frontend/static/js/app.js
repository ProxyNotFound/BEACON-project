document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const openBtn = document.getElementById("mobileMenuBtn");

  const closeSidebar = () => {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("open");
  };

  if (openBtn && sidebar && backdrop) {
    openBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("open");
    });
    backdrop.addEventListener("click", closeSidebar);
  }

  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const parent = btn.closest(".flash-msg");
      if (parent) parent.remove();
    });
  });

  document.querySelectorAll("[data-confirm]").forEach((formOrBtn) => {
    if (formOrBtn.tagName === "FORM") {
      formOrBtn.addEventListener("submit", (event) => {
        const msg = formOrBtn.getAttribute("data-confirm");
        if (msg && !window.confirm(msg)) {
          event.preventDefault();
        }
      });
    }
  });
});
