// Bootstrap-modal confirmation for any form carrying data-confirm="message"
document.addEventListener("DOMContentLoaded", function () {
  var modalEl = document.getElementById("confirmModal");
  var modal = new bootstrap.Modal(modalEl);
  var pending = null;
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      pending = form;
      document.getElementById("confirmText").textContent = form.dataset.confirm;
      modal.show();
    });
  });
  document.getElementById("confirmYes").addEventListener("click", function () {
    if (pending) { pending.removeAttribute("data-confirm"); pending.submit(); }
  });
});
