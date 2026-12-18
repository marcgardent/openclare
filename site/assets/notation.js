// A formula shown in two notations, mathematical (the default) and code; the two icons switch between them.
for (const box of document.querySelectorAll(".notation")) {
  for (const button of box.querySelectorAll(".notation-switch button")) {
    button.addEventListener("click", () => {
      box.dataset.view = button.dataset.view;
      for (const other of box.querySelectorAll(".notation-switch button")) other.setAttribute("aria-pressed", String(other === button));
    });
  }
}
