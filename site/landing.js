const courses = window.COURSES || [];
const root = document.getElementById("courses");
const search = document.getElementById("search");

function render(query = "") {
  const q = query.trim().toLowerCase();
  root.innerHTML = "";

  const shown = courses.filter(c =>
    (c.title + " " + c.description).toLowerCase().includes(q));

  if (!shown.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "No courses match.";
    root.append(empty);
    return;
  }

  for (const course of shown) {
    const card = document.createElement("a");
    card.className = "course-card";
    card.href = "./" + course.slug + "/";

    const h2 = document.createElement("h2");
    h2.textContent = course.title;
    card.append(h2);

    if (course.description) {
      const p = document.createElement("p");
      p.textContent = course.description;
      card.append(p);
    }

    const meta = document.createElement("span");
    meta.className = "course-meta";
    const topics = course.topics === 1 ? "topic" : "topics";
    const pages = course.pages === 1 ? "page" : "pages";
    meta.textContent = course.topics + " " + topics + " \u00b7 " + course.pages + " " + pages;
    card.append(meta);

    root.append(card);
  }
}

search.addEventListener("input", e => render(e.target.value));
render();
