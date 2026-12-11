document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".toggle-password").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.target);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? "Hide" : "Show";
    });
  });

  const form = document.getElementById("register-form");
  if (form) {
    form.addEventListener("submit", (event) => {
      const password = document.getElementById("password");
      const confirm = document.getElementById("confirm_password");
      if (password && confirm && password.value !== confirm.value) {
        event.preventDefault();
        confirm.setCustomValidity("Passwords do not match.");
        confirm.reportValidity();
      } else if (confirm) {
        confirm.setCustomValidity("");
      }
    });
    const confirm = document.getElementById("confirm_password");
    if (confirm) confirm.addEventListener("input", () => confirm.setCustomValidity(""));
  }
});
