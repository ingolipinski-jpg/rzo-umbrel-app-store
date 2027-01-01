"use strict";

(() => {
  const host=window.location.hostname || "umbrel.local";
  for(const node of document.querySelectorAll("[data-copy-value]")){
    if(node.dataset.copyValue.includes("umbrel.local"))node.dataset.copyValue=node.dataset.copyValue.replace("umbrel.local",host);
  }
  for(const node of document.querySelectorAll("strong,code")){
    if(node.childElementCount===0&&node.textContent.includes("umbrel.local"))node.textContent=node.textContent.replace("umbrel.local",host);
  }
})();
document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-copy-value]");

  if (!button) {
    return;
  }

  const value = button.dataset.copyValue;

  try {
    await navigator.clipboard.writeText(value);

    const originalText = button.textContent;
    button.textContent = "Kopiert ✓";

    window.setTimeout(() => {
      button.textContent = originalText;
    }, 1600);
  } catch {
    button.textContent = "Kopieren fehlgeschlagen";
  }
});
