const data = window.MANIFEST;
const root = document.getElementById("topics");
const search = document.getElementById("search");

function render(query = "") {
    const q = query.toLowerCase();
    root.innerHTML = "";
    for (const topic of data.topics) {
        const items = topic.items.filter(i =>
            (topic.title + " " + i.title).toLowerCase().includes(q));
        if (!items.length) continue;

        const section = document.createElement("section");
        const h2 = document.createElement("h2");
        h2.textContent = topic.title;
        const ul = document.createElement("ul");

        for (const item of items) {
            const li = document.createElement("li");
            const tag = document.createElement("span");
            tag.className = "tag " + item.kind;
            tag.textContent = item.kind;
            const a = document.createElement("a");
            a.href = item.href;
            a.textContent = item.title;
            li.append(tag, a);

            if (item.newtab) {                       // PDFs open in a new tab
                a.target = "_blank";
                a.rel = "noopener";
                const badge = document.createElement("span");
                badge.className = "badge";
                badge.textContent = "PDF";
                li.append(badge);
            }
            ul.append(li);
        }
        section.append(h2, ul);
        root.append(section);
    }
}

search.addEventListener("input", e => render(e.target.value));
render();