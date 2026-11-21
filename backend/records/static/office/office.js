const navigation = document.querySelector("[data-nav]");
navigation?.addEventListener("click", () => {
  const open = document.querySelector(".office-sidebar").classList.toggle("open");
  navigation.setAttribute("aria-expanded", String(open));
});
document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
const releaseMethod = document.getElementById("method");
releaseMethod?.addEventListener("change", () => {
  document.getElementById("recipient-id").required =
    releaseMethod.selectedOptions[0].dataset.idRequired === "true";
});
