// On a phone the flag and the bands come first, so a page opens further down, on what was asked for:
// a project on its title, and a section on its band, as when you tap it. Without this script a page opens at the top.
// Going back or reloading stays where the reader was.
if (matchMedia("(max-width: 760px)").matches && !location.hash && performance.getEntriesByType("navigation")[0]?.type === "navigate") {
  const open = document.querySelector(".stripe.open");
  (open.querySelector("article > .headline") ?? open.closest(".stripe:not(:first-child)"))?.scrollIntoView();
}
