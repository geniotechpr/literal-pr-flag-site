// Opens a stripe in place instead of loading its page. Without this script the stripes are plain links.

// Closed stripes arrive inside <template>, so readers without scripts only see the open one.
for (const waiting of document.querySelectorAll(".panel > template")) waiting.replaceWith(waiting.content);

const stripes = [...document.querySelectorAll(".stripe")];
const phone = matchMedia("(max-width: 760px)");
const find = (path) => stripes.find((stripe) => stripe.dataset.url === path);

function show(target) {
  for (const stripe of stripes) {
    const open = stripe === target;
    const tab = stripe.querySelector(".tab");
    const panel = stripe.querySelector(".panel");
    stripe.classList.toggle("open", open);
    panel.classList.toggle("arriving", open);
    tab.setAttribute("aria-expanded", open);
    if (open) {
      tab.setAttribute("aria-current", "page");
      panel.removeAttribute("hidden");
    } else {
      tab.removeAttribute("aria-current");
      // "until-found" lets the browser's own search look inside closed stripes.
      panel.setAttribute("hidden", "until-found");
    }
  }
  if (!target) return;
  document.title = target.dataset.title;
  document.querySelector(".skip").setAttribute("href", `#${target.id}-panel`);
}

function visit(stripe, hash = "") {
  show(stripe);
  if (hash || location.pathname !== stripe.dataset.url) history.pushState(null, "", stripe.dataset.url + hash);
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href]");
  if (!link || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const stripe = link.origin === location.origin && find(link.pathname);
  // The browser already scrolls to headers in the open stripe by itself.
  if (!stripe || (link.hash && stripe.classList.contains("open"))) return;
  event.preventDefault();

  if (link.hash) {
    visit(stripe, link.hash);
    document.getElementById(link.hash.slice(1))?.scrollIntoView();
  } else if (phone.matches) {
    // Tapping the open band closes it, as in the design.
    if (link.matches(".tab") && stripe.classList.contains("open")) return show(null);
    visit(stripe);
    stripe.scrollIntoView();
  } else {
    visit(stripe);
    scrollTo(0, 0);
    stripe.querySelector(".headline").focus({ preventScroll: true });
  }
});

for (const stripe of stripes) {
  stripe.querySelector(".panel").addEventListener("beforematch", () => visit(stripe));
}

addEventListener("popstate", () => {
  const target = find(location.pathname);
  // Following a link to a header in the open stripe also gets here, and there's nothing to open.
  if (target?.classList.contains("open")) return;
  // If the keyboard was inside the stripe that's closing, move it to the one that's opening.
  const inside = document.activeElement?.closest(".stripe");
  show(target);
  if (inside && target && inside !== target && !phone.matches) target.querySelector(".headline").focus({ preventScroll: true });
});
