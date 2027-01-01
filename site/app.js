{
  const data = JSON.parse(document.getElementById("catalog").textContent);
  const { config, items } = data;
  const $ = (id) => document.getElementById(id);
  const LABELS = { plugin: "Plugin", skill: "Skill", agent: "Agent", instruction: "Instruction", library: "Library" };
  const PLURALS = { plugin: "Plugins", skill: "Skills", agent: "Agents", instruction: "Instructions", library: "Libraries" };
  let type = "";

  // Item text is always set as text, never as HTML.
  const el = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const slug = (item) => `${item.type}-${item.name}`;
  const cap = (text) => text[0].toUpperCase() + text.slice(1);
  const overdue = (item) => item.status === "approved" && item.last_reviewed &&
    Date.now() - Date.parse(item.last_reviewed) > data.review_days * 864e5;

  function drawTypes() {
    const buttons = [["", "All"], ...Object.entries(PLURALS)].map(([key, label]) => {
      const total = items.filter((item) => !key || item.type === key).length;
      if (!total) return null;
      const button = el("button", { type: "button", textContent: `${label} ${total}` });
      button.setAttribute("aria-pressed", String(type === key));
      button.onclick = () => { type = key; drawTypes(); drawList(); $("types").querySelector("[aria-pressed=true]").focus(); };
      return button;
    });
    $("types").replaceChildren(...buttons.filter(Boolean));
  }

  function drawList() {
    const words = $("search").value.toLowerCase().split(/\s+/).filter(Boolean);
    const status = $("status").value;
    const found = items.filter((item) => {
      const text = [item.name, item.title, item.description, item.owner, item.plugin, ...item.tags].join(" ").toLowerCase();
      return (!type || item.type === type) && (!status || item.status === status) && words.every((word) => text.includes(word));
    });
    $("count").textContent = `${found.length} of ${items.length} items`;
    $("items").replaceChildren(...found.map((item) => el("li", {}, el("a", { href: `#${slug(item)}` },
      el("span", { textContent: LABELS[item.type] }),
      el("span", { className: "main" }, el("strong", { textContent: item.title }),
        el("span", { className: "about", textContent: item.description })),
      el("span", { className: item.status, textContent: cap(item.status) })))));
    if (!found.length) {
      $("items").append(el("li", { className: "empty", textContent: "Nothing matches. Try fewer words or another type." }));
    }
  }

  function copyRow(text) {
    const code = el("code", { textContent: text });
    const button = el("button", { type: "button", textContent: "Copy" });
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(text);
        button.textContent = "Copied";
      } catch {
        getSelection().selectAllChildren(code);
        button.textContent = "Selected, now copy";
      }
      setTimeout(() => { button.textContent = "Copy"; }, 2000);
    };
    return el("div", { className: "copy" }, code, button);
  }

  function drawItem(item) {
    const parts = [
      el("a", { href: "#", textContent: "Back to all items" }),
      el("h2", { textContent: item.title, tabIndex: -1 }),
      el("p", { textContent: item.description }),
    ];
    if (item.status === "deprecated") parts.push(el("p", { className: "warn", textContent: "Deprecated. Do not start using this item." }));
    if (item.status === "experimental") parts.push(el("p", { className: "warn", textContent: "Experimental. It has not been approved for general use, so check its output closely." }));
    if (item.runs_code) parts.push(el("p", { className: "warn", textContent: "This plugin can run code or connect to other systems. Read its files before you install it." }));

    if (item.plugin && item.status !== "deprecated") {
      parts.push(el("h3", { textContent: item.type === "plugin" ? "Install" : `Install with the ${item.plugin} plugin` }),
        copyRow(`copilot plugin install ${item.plugin}@${config.name}`),
        el("p", { textContent: "First time only: add this catalog." }),
        copyRow(`copilot plugin marketplace add ${config.marketplace_source}`));
    }
    if (item.url) parts.push(el("p", {}, el("a", { href: item.url, rel: "noopener", textContent: "Open the library" })));

    const facts = [["Type", LABELS[item.type]], ["Owner", item.owner], ["Status", cap(item.status)], ["Version", item.version],
      ["Language", item.language], ["Data", cap(item.data_classification)],
      ["Last reviewed", (item.last_reviewed || "Not yet") + (overdue(item) ? " (overdue)" : "")], ["Tags", item.tags.join(", ")]];
    parts.push(el("h3", { textContent: "Details" }), el("dl", {}, ...facts.filter(([, value]) => value)
      .flatMap(([name, value]) => [el("dt", { textContent: name }), el("dd", { textContent: value })])));
    const source = config.source_url.replace("{path}", item.path.split("/").map(encodeURIComponent).join("/"));
    parts.push(el("p", {}, el("a", { href: source, rel: "noopener", textContent: "View source" })));
    if (item.body) parts.push(el("h3", { textContent: "Full text" }), el("pre", { textContent: item.body }));
    $("item-view").replaceChildren(...parts);
  }

  function route(event) {
    const item = items.find((entry) => slug(entry) === location.hash.slice(1));
    $("list-view").hidden = Boolean(item);
    $("item-view").hidden = !item;
    if (item) {
      drawItem(item);
      if (event) { $("item-view").querySelector("h2").focus({ preventScroll: true }); $("item-view").scrollIntoView(); }
    }
  }

  document.title = config.title;
  $("site-title").textContent = config.title;
  $("submit").href = config.submit_url;
  $("built").textContent = `Built ${new Date(data.generated_at).toLocaleString()}`;
  $("search").oninput = () => { if (location.hash) location.hash = ""; drawList(); };
  $("status").onchange = drawList;
  addEventListener("hashchange", route);
  drawTypes();
  drawList();
  route();
}
