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

// Amount fields: thousands separators while typing; Persian digits are accepted.
const FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩";
function groupAmount(value) {
  const plain = value
    .replace(/[۰-۹٠-٩]/g, (d) => String(FA_DIGITS.indexOf(d) % 10))
    .replace(/[^\d.]/g, "");
  const [whole, ...rest] = plain.split(".");
  const grouped = whole.replace(/^0+(?=\d)/, "").replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return rest.length ? `${grouped}.${rest.join("").slice(0, 2)}` : grouped;
}
document.querySelectorAll("input[data-money]").forEach((input) => {
  input.addEventListener("input", () => {
    const digitsBefore = input.value.slice(0, input.selectionStart).replace(/[^\d۰-۹٠-٩.]/g, "").length;
    input.value = groupAmount(input.value);
    let pos = 0;
    for (let seen = 0; pos < input.value.length && seen < digitsBefore; pos++) {
      if (/[\d.]/.test(input.value[pos])) seen++;
    }
    input.setSelectionRange(pos, pos);
  });
});
