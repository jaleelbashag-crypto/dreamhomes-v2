document.querySelectorAll(".toggle-password").forEach((button) => {
  button.addEventListener("click", () => {
    const field = document.getElementById(button.dataset.target);
    if (!(field instanceof HTMLInputElement)) return;

    const shouldShow = field.type === "password";
    field.type = shouldShow ? "text" : "password";
    button.textContent = shouldShow ? "Hide" : "Show";
    button.setAttribute("aria-pressed", String(shouldShow));
  });
});