const dialog = document.getElementById("undo-dialog");
if (dialog) {
  document.querySelectorAll("[data-undo]").forEach((btn) => {
    btn.addEventListener("click", () => {
      dialog.querySelector("form").action = btn.dataset.undo;
      dialog.querySelector("[data-undo-id]").textContent = btn.dataset.id;
      dialog.querySelector("[name=back]").value = btn.dataset.back || "";
      dialog.showModal();
    });
  });
  dialog.querySelector("[data-undo-cancel]").addEventListener("click", () => dialog.close());
}
