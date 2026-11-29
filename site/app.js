const data = window.MANIFEST;
const root = document.getElementById("topics");
const search = document.getElementById("search");

function render(query = "") {
  const q = query.toLowerCase();
  root.innerHTML = "";

  for (const sec of data.sections) {
    const block = document.createElement("div");
    block.className = "section";
    const h2 = document.createElement("h2");
    h2.textContent = sec.title;
    block.append(h2);

    for (const topic of sec.topics) {
      const items = topic.items.filter(i =>
        (sec.title + " " + topic.title + " " + i.title).toLowerCase().includes(q));
      if (!items.length) continue;

      const section = document.createElement("section");
      const h3 = document.createElement("h3");
      h3.textContent = topic.title;
      const ul = document.createElement("ul");

      for (const item of items) {
        const li = document.createElement("li");
        const tag = document.createElement("span");
        tag.className = "tag " + item.kind;
        tag.textContent = item.kind;
        const a = document.createElement("a");
        a.href = item.href;
        a.textContent = item.title;
        a.target = "_blank";                     // every link opens in a new tab
        a.rel = "noopener";
        li.append(tag, a);

        if (item.href.endsWith(".pdf")) {        // badge only for PDFs
          const badge = document.createElement("span");
          badge.className = "badge";
          badge.textContent = "PDF";
          li.append(badge);
        }
        ul.append(li);
      }
      section.append(h3, ul);
      block.append(section);
    }
    if (block.children.length > 1) root.append(block);   // skip sections with no matches
  }
}

search.addEventListener("input", e => render(e.target.value));
render();

// light / dark toggle: shows "Dark" while in light mode, "Bright" while in dark mode
const toggle = document.getElementById("theme-toggle");
const html = document.documentElement;

function setLabel() {
  toggle.textContent = html.getAttribute("data-theme") === "dark" ? "Bright" : "Dark";
}

toggle.addEventListener("click", () => {
  const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
  html.setAttribute("data-theme", next);
  try { localStorage.setItem("theme", next); } catch (e) {}
  setLabel();
});

setLabel();