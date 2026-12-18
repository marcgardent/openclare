// A Copy button beside each code block and each address to paste, outside
// the part that scrolls, so that it stays in view whatever the width.

const french = document.documentElement.lang === "fr";
const words = french ? { copy: "Copier", copied: "Copié", label: "Copier dans le presse-papiers" } : { copy: "Copy", copied: "Copied", label: "Copy to the clipboard" };

/** The text to paste: the commands as typed, without their prompts. */
function textOf(element) {
  const clone = element.cloneNode(true);
  for (const prompt of clone.querySelectorAll(".prompt")) prompt.remove();
  return clone.textContent.replace(/\s+$/, "");
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Without the clipboard API (a page not served over https): a hidden field.
    const field = Object.assign(document.createElement("textarea"), { value: text });
    field.setAttribute("readonly", "");
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.append(field);
    field.select();
    const done = document.execCommand("copy");
    field.remove();
    return done;
  }
}

for (const element of document.querySelectorAll(".prose pre:not(.notation-code):not(.plate pre), .prose .option li > code:only-of-type")) {
  const wrap = Object.assign(document.createElement("div"), { className: element.tagName === "PRE" ? "copyable block" : "copyable inline" });
  element.before(wrap);
  const button = Object.assign(document.createElement("button"), { type: "button", className: "copy", textContent: words.copy });
  button.setAttribute("aria-label", words.label);
  let timer;
  button.addEventListener("click", async () => {
    if (!(await copy(textOf(element)))) return;
    button.textContent = words.copied;
    button.classList.add("done");
    clearTimeout(timer);
    timer = setTimeout(() => {
      button.textContent = words.copy;
      button.classList.remove("done");
    }, 1500);
  });
  wrap.append(element, button);
}
