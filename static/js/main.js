document.addEventListener("DOMContentLoaded", () => {
  const nav = document.querySelector(".nav");
  document.addEventListener("click", (event) => {
    if (nav && !event.target.closest(".nav") && !event.target.closest(".menu-toggle")) {
      nav.classList.remove("open");
    }
  });
});
