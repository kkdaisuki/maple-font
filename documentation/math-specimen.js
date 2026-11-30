const byId = id => document.getElementById(id);
const codeLabel = char => "U+" + char.codePointAt(0).toString(16).toUpperCase().padStart(4, "0");
const alphabetSamples = Array.from(document.querySelectorAll("#alphabets .row .letters"), node => ({
  node, chars: Array.from(node.textContent)
}));
let report;

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function mathNode(tag, attributes = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/1998/Math/MathML", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

function fillTable(id, entries) {
  const rows = Object.entries(entries).map(([name, value]) => {
    const row = document.createElement("tr");
    const label = element("th", name);
    label.scope = "row";
    row.append(label, ...(Array.isArray(value) ? value : [value]).map(cell => element("td", cell)));
    return row;
  });
  byId(id).replaceChildren(...rows);
}

function showConstruction() {
  if (!report) return;
  const direction = byId("direction").value;
  const char = byId("symbol").value;
  if (!char) {
    byId("stretch-proof").firstElementChild.replaceChildren();
    byId("construction").textContent = "";
    return;
  }
  const targetEm = byId("extent").valueAsNumber;
  const extent = targetEm + "em";
  const unitsPerEm = report.info["Units per em"];
  const operator = mathNode("mo", {stretchy: "true", symmetric: "false"}, char);
  const {sizes, parts} = report.variants[direction][char];
  if (!parts.length && sizes.length) {
    // Keep fixed-size operators on the selected face between optical sizes
    // and beyond its largest variant, where engines can search fallback fonts.
    const advance = sizes.find(size => size >= targetEm * unitsPerEm) ?? sizes[sizes.length - 1];
    const size = advance / unitsPerEm;
    operator.setAttribute("minsize", size + "em");
    operator.setAttribute("maxsize", size + "em");
  }
  const base = mathNode("mspace", direction === "vertical"
    ? {height: extent, width: ".5em"}
    : {height: ".5em", width: extent});
  if (direction === "vertical" && !parts.length) {
    // A fixed variant can overshoot or fall short of the bar. Center both on the math axis.
    const axisEm = report.constants.AxisHeight.default / unitsPerEm;
    const depthEm = Math.max(0, targetEm / 2 - axisEm);
    base.setAttribute("height", (targetEm - depthEm) + "em");
    base.setAttribute("depth", depthEm + "em");
    operator.setAttribute("symmetric", "true");
  }
  base.style.backgroundColor = "#c5dfd7";
  let sample;
  if (direction === "horizontal") {
    // Horizontal accents take their target from the base width in MathML.
    const width = operator.getAttribute("maxsize");
    const accentBase = width ? mathNode("mpadded", {width}, base) : base;
    sample = mathNode("mover", {accent: "true"}, accentBase, operator);
  } else if (char === "√") {
    sample = mathNode("msqrt", {}, base);
  } else {
    sample = mathNode("mrow", {}, operator, base);
  }
  byId("stretch-proof").firstElementChild.replaceChildren(sample);
  byId("extent-value").value = targetEm + " em";
  byId("construction").textContent = "Variant advances (font units): " + sizes.join(", ")
    + ". Assembly: " + (parts.join(" · ") || "none") + ".";
}

function selectDirection() {
  if (!report) return;
  const chars = Object.keys(report.variants[byId("direction").value]);
  byId("symbol").replaceChildren(...chars.map(char => new Option(char + "  " + codeLabel(char), char)));
  byId("symbol").value = byId("direction").value === "vertical" ? "(" : "^";
  if (byId("symbol").selectedIndex < 0) byId("symbol").selectedIndex = 0;
  showConstruction();
}

function showCoverage() {
  if (!report) return;
  const query = byId("lookup").value.trim();
  const block = byId("block").value;
  let chars = block ? report.blocks[block] : Object.values(report.blocks).join("");
  let message = Array.from(chars).length + (block ? " encoded characters in " + block + "." : " encoded characters.");
  if (query) {
    const match = /^(?:U\+)?([\da-f]{1,6})$/i.exec(query);
    const code = match ? Number.parseInt(match[1], 16) : NaN;
    chars = "";
    if (!(code <= 0x10ffff)) {
      message = "Enter a hexadecimal code point from U+0000 to U+10FFFF.";
    } else {
      const char = String.fromCodePoint(code);
      const blockName = Object.keys(report.blocks).find(name => report.blocks[name].includes(char));
      if (blockName) chars = char;
      message = codeLabel(char) + (blockName ? " is encoded in " + blockName + "." : " is absent from this face.");
    }
  }
  byId("coverage-status").textContent = message;
  byId("coverage").replaceChildren(...Array.from(chars, char => {
    const cell = element("div", "", "glyph");
    const addCircle = /\p{M}/u.test(char) && Object.hasOwn(report.characterNames, "◌");
    const glyph = element("span", addCircle ? "◌" + char : char, "letters");
    glyph.dir = "ltr";
    cell.append(glyph, element("small", codeLabel(char)), element("span", report.characterNames[char], "character-name"));
    return cell;
  }));
}

function showSamples(data, otherData, face) {
  const hasGlyph = char => Object.hasOwn(data.characterNames, char);
  for (const math of document.querySelectorAll(".hero math, #layout math")) {
    const chars = Array.from(math.textContent.trim()).filter(char => !/\s/u.test(char));
    if (math.querySelector("msqrt, mroot")) chars.push("√");
    math.toggleAttribute("hidden", !chars.every(hasGlyph));
  }
  for (const group of document.querySelectorAll(".hero, #layout figure, #layout details")) {
    group.hidden = !group.querySelector("math:not([hidden])");
  }
  for (const {node, chars} of alphabetSamples) {
    const style = node.style.fontStyle;
    const sampleData = style && style !== face ? otherData : data;
    node.textContent = sampleData
      ? chars.filter(char => Object.hasOwn(sampleData.characterNames, char)).join("").trim()
      : "";
    node.closest(".row").hidden = !node.textContent;
  }
}

function showReport(data) {
  report = data;
  fillTable("font-info", data.info);
  const constants = {};
  for (const [name, record] of Object.entries(data.constants)) {
    const unit = name.includes("Percent") ? "%" : "";
    constants[name] = [record.default + unit, record.limits.join(" / ") || "—"];
  }
  fillTable("constants", constants);
  byId("ssty").textContent = data.ssty ? "GSUB script-style alternates (ssty) present." : "No GSUB script-style alternates (ssty) in this face.";
  byId("alphabet-list").replaceChildren(...Object.entries(data.alphabets).map(([name, chars]) => {
    const row = element("div", "", "row");
    row.append(element("span", name, "label"), element("span", chars, "letters"));
    return row;
  }));
  byId("operator-proof").replaceChildren(...Array.from(data.operators, char => {
    const pair = mathNode("math", {"aria-label": codeLabel(char) + " inline and display"});
    for (const displaystyle of ["false", "true"]) {
      pair.append(mathNode("mstyle", {displaystyle}, mathNode("mo", {largeop: "true"}, char)));
    }
    const sample = element("div", "", "operator-sample");
    sample.title = data.characterNames[char];
    sample.append(pair, element("small", codeLabel(char)));
    return sample;
  }));
  byId("block").replaceChildren(new Option("All characters", ""), ...Object.keys(data.blocks).map(name => new Option(name)));
  selectDirection();
  showCoverage();
}

async function loadAssets(face) {
  const italic = face === "italic";
  const suffix = italic ? "-Italic" : "";
  const url = "../fonts/Math/MapleMonoMath" + suffix + "%5Bwght%5D.specimen.json";
  const [faces, response] = await Promise.all([
    document.fonts.load((italic ? "italic " : "") + "400 16px Maple"),
    fetch(url, {cache: "no-cache"})
  ]);
  if (!faces.length || !response.ok) throw new Error("Missing specimen assets");
  return response.json();
}

async function loadFace() {
  const face = byId("face").value;
  const style = face === "italic" ? "italic" : "normal";
  const main = document.querySelector("main");
  main.classList.remove("ready");
  document.documentElement.style.setProperty("--face", style);
  byId("font-status").textContent = "Loading Maple Mono Math…";
  try {
    const [data, otherData] = await Promise.all([
      loadAssets(face), loadAssets(face === "italic" ? "upright" : "italic").catch(() => null)
    ]);
    if (byId("face").value !== face) return;
    showSamples(data, otherData, style);
    showReport(data);
    main.classList.add("ready");
    byId("font-status").textContent = data.info["Full name"] + " · " + data.info.Version;
  } catch {
    if (byId("face").value !== face) return;
    report = undefined;
    for (const id of ["font-info", "constants", "ssty", "alphabet-list", "operator-proof", "block",
      "coverage", "coverage-status", "symbol", "construction"]) byId(id).replaceChildren();
    byId("stretch-proof").firstElementChild.replaceChildren();
    byId("font-status").textContent = "Specimen assets unavailable. Run uv run python -m scripts.math_font and serve the repository over HTTP.";
  }
}

byId("weight").addEventListener("input", event => {
  document.documentElement.style.setProperty("--weight", event.target.value);
  byId("weight-value").value = event.target.value;
});
byId("face").addEventListener("change", loadFace);
byId("direction").addEventListener("change", selectDirection);
byId("symbol").addEventListener("change", showConstruction);
byId("extent").addEventListener("input", showConstruction);
byId("block").addEventListener("change", () => {
  byId("lookup").value = "";
  showCoverage();
});
byId("lookup").addEventListener("input", showCoverage);
loadFace();
