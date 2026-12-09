const guide = document.querySelector("[data-guide]");

if (guide) {
  const key = `karmolab.guide.${guide.dataset.guide}`;
  try {
    if (!localStorage.getItem(key)) {
      guide.open = true;
      localStorage.setItem(key, "seen");
    }
  } catch {
    // The native disclosure still works if the browser disables local storage.
  }

  function closeGuide() {
    guide.open = false;
    guide.querySelector("summary").focus();
  }

  guide.querySelector("button").addEventListener("click", closeGuide);
  guide.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && guide.open) closeGuide();
  });
}
