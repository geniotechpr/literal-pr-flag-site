// The star spins when a page opens, when the mouse moves onto it, and every ten seconds.
// Clicking it opens the whole photo. Without this script it's a plain link to the picture.
{
  const emblem = document.querySelector(".emblem");
  const star = emblem.querySelector(".star");
  const photo = document.querySelector("dialog.photo");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let turn;

  const spin = () => {
    if (still.matches || document.hidden || photo?.open || turn?.playState === "running") return;
    turn = star.animate({ rotate: ["0turn", "1turn"] }, { duration: 1400, easing: "cubic-bezier(0.45, 0, 0.2, 1)" });
  };
  spin();
  setInterval(spin, 10_000);
  emblem.addEventListener("pointerenter", (event) => {
    if (event.pointerType === "mouse") spin();
  });

  if (photo) {
    emblem.addEventListener("click", (event) => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      photo.showModal();
    });
    // Anywhere but the picture and its caption closes it. The Escape key does too.
    photo.addEventListener("click", (event) => {
      if (!event.target.closest("figure")) photo.close();
    });
  }
}
