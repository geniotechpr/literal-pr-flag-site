// A link icon next to every header copies the address that opens the page right there.
// Without this script the addresses still work, and only the icons are missing.
{
  const toast = document.createElement("p");
  toast.className = "toast";
  toast.setAttribute("role", "status");
  document.body.append(toast);
  let timer;
  const say = (text) => {
    toast.textContent = text;
    toast.classList.add("shown");
    clearTimeout(timer);
    timer = setTimeout(() => toast.classList.remove("shown"), 3000);
  };

  const copy = async (event) => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const { href, origin } = event.currentTarget;
    if (origin === location.origin) history.replaceState(null, "", href);
    try {
      await navigator.clipboard.writeText(href);
      say("Link copied");
    } catch {
      say(`Copy this link: ${href}`);
    }
  };

  // Set data-site on <html> to copy links to another address than this one.
  const site = document.documentElement.dataset.site ?? location.origin;
  for (const header of document.querySelectorAll("[data-path] :is(.headline, h2[id], h3[id], h4[id], h5[id])")) {
    // The main header needs no # part: the page opens on it.
    const anchor = header.id && `#${header.id.split("/").pop()}`;
    const link = document.createElement("a");
    link.className = "anchor";
    link.href = site + header.closest("[data-path]").dataset.path + anchor;
    link.title = "Copy link";
    link.setAttribute("aria-label", "Copy link to this header");
    link.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>';
    link.addEventListener("click", copy);
    header.append(link);
    // A finger can't hover, so tapping the header shows its icon.
    header.addEventListener("click", () => {
      document.querySelector(".picked")?.classList.remove("picked");
      header.classList.add("picked");
    });
  }
}
