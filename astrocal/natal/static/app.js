"use strict";

// Every text shown in the interface, in one place so it can be translated.
const TEXT = {
  appName: "AstroNatal",
  tagline: "Positions, houses, aspects and asteroids for a moment of birth. Everything is computed on this computer.",
  formHeading: "Birth data",
  date: "Date",
  time: "Time",
  place: "Place of birth",
  placeHint: "Type at least two letters and choose from the list. Add a comma and a country to narrow it down, e.g. “Lund, Sweden”.",
  alias: "Alias",
  optional: "(optional, shown in the result and the file names)",
  calculate: "Calculate",
  foldLegend: "This time occurred twice that night, because the clocks were turned back. Which one?",
  confirmHeading: "Please check",
  confirmIntro: "The chart will be computed for this moment and place.",
  confirm: "Confirm",
  edit: "Edit",
  tabPositions: "Positions",
  tabHouses: "Houses",
  tabAspects: "Aspects",
  tabAsteroids: "Asteroids",
  planetAspects: "Planet aspects",
  otherAspects: "Other aspects",
  noAspects: "None.",
  asteroidsIntro: "Asteroids in astro-seek’s groups and order. A row without a position says why.",
  colPoint: "Point",
  colAspect: "Aspect",
  colOrb: "Orb",
  colMotion: "Motion",
  colName: "Name",
  applying: "Applying",
  separating: "Separating",
  tabFactsheet: "Faktaark",
  factsheetIntro: "The fact sheet applies fixed rules to the chart and writes out every conclusion, in Swedish Markdown.",
  tabExport: "Export",
  exportIntro: "Save the result as a web page, as text in astro-seek’s format or as the fact sheet in Markdown, or copy the text.",
  downloadMarkdown: "Faktaark (Markdown)",
  downloadHtml: "Download HTML",
  downloadText: "Download text",
  copyText: "Copy to clipboard",
  copied: "Copied to the clipboard.",
  copyFailed: "Copying is not possible in this browser. Use the download buttons under Export instead.",
  downloaded: "Saved as {name} in your downloads folder.",
  notesHeading: "Notes",
  newChart: "New chart",
  quit: "Quit",
  stoppedHeading: "AstroNatal has stopped",
  stoppedText: "You can close this tab. Start AstroNatal again to compute another chart.",
  resultTitle: "Natal chart",
  resultTitleAlias: "Natal chart – {alias}",
  summaryLocal: "Local time",
  summaryDst: "Summer time",
  summaryUtc: "UTC",
  summaryPlace: "Place",
  summaryZone: "Time zone",
  summaryCoordinates: "Coordinates",
  summaryHouses: "House system",
  summaryAlias: "Alias",
  yes: "yes",
  no: "no",
  colBody: "Body",
  colSign: "Sign",
  colDegree: "Degree",
  colLongitude: "Longitude",
  colHouse: "House",
  colR: "R",
  colSpeed: "Speed",
  colAngle: "Angle",
  moonPhase: "Moon phase: {angle} ({name})",
  errorDate: "Please enter a date between 1900-01-01 and 2099-12-31.",
  errorTime: "Please enter the time of birth. Without a time nothing can be computed.",
  errorPlace: "Please choose a place from the suggestions.",
  errorFold: "Please choose one of the two times.",
  errorServer: "AstroNatal is not responding. It may have stopped; please start it again.",
  errorGeneral: "Something went wrong. Please try again.",
  noPlaces: "No places found.",
  footer: "AstroNatal {app} · Swiss Ephemeris via pyswisseph {swe}, AGPL-3.0 · Place data: GeoNames, CC BY 4.0",
};

function t(key, values) {
  let text = TEXT[key];
  // split/join, not replace: replace would read "$&" and similar in a value
  // (an alias, say) as substitution patterns.
  for (const [name, value] of Object.entries(values || {})) {
    text = text.split("{" + name + "}").join(String(value));
  }
  return text;
}

const $ = (id) => document.getElementById(id);

const state = {
  geonameid: null,     // the chosen place; free text without a choice is not accepted
  suggestions: [],
  active: -1,
  searchTimer: null,
  searchSeq: 0,
  fold: null,
  needsFold: false,
  result: null,
};

// --- talking to the local server -------------------------------------------

async function post(endpoint, body) {
  let response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (e) {
    throw new Error(t("errorServer"));
  }
  let data = null;
  try {
    data = await response.json();
  } catch (e) {
    data = null;
  }
  if (!response.ok) {
    throw new Error(data && data.message ? data.message : t("errorGeneral"));
  }
  return data;
}

// --- small DOM helpers: text is always set with textContent, never parsed as markup

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

function show(id, visible) {
  $(id).hidden = !visible;
}

function showError(id, message) {
  const node = $(id);
  node.textContent = message || "";
  node.hidden = !message;
}

function fillSummary(dl, rows) {
  dl.replaceChildren();
  for (const [label, value] of rows) {
    dl.append(el("dt", label), el("dd", value));
  }
}

// A numeric cell or heading: right-aligned (td.num and th.num in app.css).
function num(text) { return { text, className: "num" }; }

// Headings and cells are strings or { text, className }; give a column's
// heading the class "num" when its values have it.
function fillTable(table, head, rows, rowClass) {
  const thead = el("thead");
  const tr = el("tr");
  for (const h of head) tr.append(el("th", h.text !== undefined ? h.text : h, h.className));
  thead.append(tr);
  const tbody = el("tbody");
  rows.forEach((cells, i) => {
    const row = el("tr");
    const cls = rowClass ? rowClass(i) : "";
    if (cls) row.className = cls;
    for (const cell of cells) {
      row.append(el("td", cell.text !== undefined ? cell.text : cell, cell.className));
    }
    tbody.append(row);
  });
  table.replaceChildren(thead, tbody);
}

// --- place suggestions ------------------------------------------------------

function closeSuggestions() {
  state.suggestions = [];
  state.active = -1;
  $("place-list").replaceChildren();
  show("place-list", false);
  $("place").setAttribute("aria-expanded", "false");
  $("place").removeAttribute("aria-activedescendant");
}

function renderSuggestions() {
  const list = $("place-list");
  list.replaceChildren();
  if (!state.suggestions.length) {
    const li = el("li", t("noPlaces"));
    li.setAttribute("aria-disabled", "true");
    list.append(li);
  }
  state.suggestions.forEach((s, i) => {
    const li = el("li", s.label);
    li.id = "place-option-" + i;
    li.setAttribute("role", "option");
    li.setAttribute("aria-selected", i === state.active ? "true" : "false");
    li.addEventListener("mousedown", (event) => {
      event.preventDefault();  // keep focus in the field
      choosePlace(i);
    });
    list.append(li);
  });
  show("place-list", true);
  $("place").setAttribute("aria-expanded", "true");
  if (state.active >= 0) {
    $("place").setAttribute("aria-activedescendant", "place-option-" + state.active);
    $("place-option-" + state.active).scrollIntoView({ block: "nearest" });
  }
}

function choosePlace(i) {
  const s = state.suggestions[i];
  if (!s) return;
  state.geonameid = s.id;
  $("place").value = s.label;
  closeSuggestions();
}

async function searchPlaces(query) {
  const seq = ++state.searchSeq;
  let found;
  try {
    const response = await fetch("api/places?q=" + encodeURIComponent(query));
    if (!response.ok) return;
    found = await response.json();
  } catch (e) {
    return;
  }
  // Drop the answer if a newer search is running, the text changed, or the
  // field lost focus meanwhile (the list would stay open over the form).
  if (seq !== state.searchSeq || $("place").value !== query || document.activeElement !== $("place")) return;
  state.suggestions = found;
  state.active = -1;
  renderSuggestions();
}

function onPlaceInput() {
  state.geonameid = null;  // typing invalidates an earlier choice
  clearTimeout(state.searchTimer);
  const query = $("place").value;
  if (query.trim().length < 2) {
    closeSuggestions();
    return;
  }
  state.searchTimer = setTimeout(() => searchPlaces(query), 150);
}

function onPlaceKey(event) {
  const open = !$("place-list").hidden && state.suggestions.length > 0;
  if (event.key === "ArrowDown" && open) {
    state.active = (state.active + 1) % state.suggestions.length;
    renderSuggestions();
    event.preventDefault();
  } else if (event.key === "ArrowUp" && open) {
    state.active = state.active <= 0 ? state.suggestions.length - 1 : state.active - 1;
    renderSuggestions();
    event.preventDefault();
  } else if (event.key === "Enter" && open && state.active >= 0) {
    choosePlace(state.active);
    event.preventDefault();
  } else if (event.key === "Escape") {
    closeSuggestions();
  }
}

// --- birth data, ambiguous times, confirmation --------------------------------

function inputBody() {
  const body = { date: $("date").value, time: $("time").value, geonameid: state.geonameid };
  if (state.fold !== null) body.fold = state.fold;
  return body;
}

function validate() {
  const date = $("date").value;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || date < "1900-01-01" || date > "2099-12-31") return t("errorDate");
  if (!/^\d{2}:\d{2}$/.test($("time").value)) return t("errorTime");
  if (state.geonameid === null) return t("errorPlace");
  if (state.needsFold && state.fold === null) return t("errorFold");
  return "";
}

function resetFold() {
  state.fold = null;
  state.needsFold = false;
  $("fold-options").replaceChildren();
  show("fold-choice", false);
}

function showFoldOptions(options) {
  state.needsFold = true;
  state.fold = null;
  const box = $("fold-options");
  box.replaceChildren();
  for (const option of options) {
    const label = el("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "fold";
    radio.value = String(option.fold);
    radio.addEventListener("change", () => { state.fold = option.fold; });
    label.append(radio, el("span", option.label));
    box.append(label);
  }
  show("fold-choice", true);
}

function summaryRows(s, alias) {
  const rows = [
    [t("summaryLocal"), `${s.local} ${s.abbreviation} (${s.offset})`],
    [t("summaryDst"), s.dst ? t("yes") : t("no")],
    [t("summaryUtc"), s.utc],
    [t("summaryPlace"), s.place],
    [t("summaryZone"), s.timezone],
    [t("summaryCoordinates"), s.coordinates],
    [t("summaryHouses"), s.house_system],
  ];
  if (alias) rows.unshift([t("summaryAlias"), alias]);
  return rows;
}

async function onCalculate(event) {
  event.preventDefault();
  closeSuggestions();
  const problem = validate();
  showError("form-error", problem);
  if (problem) return;
  $("calculate").disabled = true;
  try {
    const answer = await post("api/resolve", inputBody());
    if (answer.status === "ambiguous") {
      showFoldOptions(answer.options);
      showError("form-error", t("errorFold"));
      return;
    }
    if (answer.status !== "ok") throw new Error(t("errorGeneral"));
    fillSummary($("confirm-summary"), summaryRows(answer.summary, $("alias").value));
    showError("confirm-error", "");
    show("form-view", false);
    show("confirm-view", true);
    $("confirm").focus();
  } catch (e) {
    showError("form-error", e.message);
  } finally {
    $("calculate").disabled = false;
  }
}

function onEdit() {
  show("confirm-view", false);
  show("form-view", true);
  $("date").focus();
}

async function onConfirm() {
  $("confirm").disabled = true;
  try {
    const body = inputBody();
    body.alias = $("alias").value;
    const result = await post("api/chart", body);
    if (result.status !== "ok") throw new Error(t("errorGeneral"));
    renderResult(result);
  } catch (e) {
    showError("confirm-error", e.message);
  } finally {
    $("confirm").disabled = false;
  }
}

// --- result -----------------------------------------------------------------

function renderResult(r) {
  state.result = r;
  $("result-heading").textContent = r.alias ? t("resultTitleAlias", { alias: r.alias }) : t("resultTitle");
  fillSummary($("result-summary"), summaryRows(r.summary, ""));
  const polar = r.notes.find((n) => n.startsWith("Placidus is undefined"));
  $("result-note").textContent = polar || "";
  show("result-note", Boolean(polar));

  fillTable($("positions-table"),
    [t("colBody"), t("colSign"), t("colDegree"), num(t("colLongitude")), num(t("colHouse")), t("colR"),
      num(t("colSpeed"))],
    r.positions.map((p) => [p.body, p.sign, p.degree, num(p.longitude), num(p.house),
      p.retrograde ? "R" : "", num(p.speed)]));
  $("moon-phase").textContent = t("moonPhase", { angle: r.moon_phase.angle, name: r.moon_phase.name });

  for (const section of ["planet", "other"]) {
    const rows = r.aspects[section];
    fillTable($(section + "-aspects-table"),
      [t("colPoint"), t("colAspect"), t("colPoint"), num(t("colOrb")), t("colMotion")],
      rows.map((a) => [a.a, a.aspect, a.b, num(a.orb),
        a.applying ? t("applying") : t("separating")]));
    show(section + "-aspects-table", rows.length > 0);
    show(section + "-aspects-none", rows.length === 0);
  }
  renderAsteroids(r.asteroids);
  $("factsheet-text").textContent = r.export.markdown;
  $("factsheet-status").textContent = "";

  fillTable($("houses-table"), [num(t("colHouse")), t("colSign"), t("colDegree"), t("colAngle")],
    r.houses.map((h) => [num(h.house), h.sign, h.degree, h.angle]),
    (i) => (r.houses[i].angle ? "angle" : ""));

  const notes = $("notes");
  notes.replaceChildren(...r.notes.map((n) => el("li", n)));
  $("export-status").textContent = "";

  selectTab("positions");
  show("form-view", false);
  show("confirm-view", false);
  show("result-view", true);
  show("new-chart", true);
  $("result-heading").focus();
}

function renderAsteroids(groups) {
  const box = $("asteroid-groups");
  box.replaceChildren();
  for (const g of groups) {
    const table = el("table");
    fillTable(table, [t("colName"), t("colSign"), num(t("colDegree")), t("colR"), num(t("colHouse"))],
      g.rows.map((a) => (a.status === "ok"
        ? [a.name, a.sign, num(a.degree), a.retrograde ? "R" : "", num(a.house)]
        : [a.name, { text: a.status_text, className: "status" }, "", "", ""])));
    const wrap = el("div", null, "table-wrap");
    wrap.append(table);
    box.append(el("h3", g.name), wrap);
  }
}

const TABS = ["positions", "houses", "aspects", "asteroids", "factsheet", "export"];

function selectTab(name) {
  for (const tab of TABS) {
    const selected = tab === name;
    $("tab-" + tab).setAttribute("aria-selected", selected ? "true" : "false");
    $("tab-" + tab).tabIndex = selected ? 0 : -1;
    show("panel-" + tab, selected);
  }
}

function onTabKey(event) {
  const current = TABS.findIndex((tab) => $("tab-" + tab).getAttribute("aria-selected") === "true");
  let next = -1;
  if (event.key === "ArrowRight") next = (current + 1) % TABS.length;
  if (event.key === "ArrowLeft") next = (current + TABS.length - 1) % TABS.length;
  if (next >= 0) {
    selectTab(TABS[next]);
    $("tab-" + TABS[next]).focus();
    event.preventDefault();
  }
}

function download(content, name, type) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  $("export-status").textContent = t("downloaded", { name });
}

async function onCopy(text, statusId) {
  try {
    await navigator.clipboard.writeText(text);
    $(statusId).textContent = t("copied");
  } catch (e) {
    $(statusId).textContent = t("copyFailed");
  }
}

// Empties everything that holds birth data or a result, hidden parts too.
function clearData() {
  $("chart-form").reset();
  state.geonameid = null;
  state.result = null;
  resetFold();
  closeSuggestions();
  for (const id of ["confirm-summary", "result-summary", "positions-table", "houses-table",
    "planet-aspects-table", "other-aspects-table", "asteroid-groups", "notes"]) {
    $(id).replaceChildren();
  }
  for (const id of ["result-heading", "result-note", "moon-phase", "export-status",
    "factsheet-text", "factsheet-status"]) {
    $(id).textContent = "";
  }
  showError("form-error", "");
  showError("confirm-error", "");
}

function onNewChart() {
  clearData();
  show("result-view", false);
  show("confirm-view", false);
  show("new-chart", false);
  show("form-view", true);
  $("date").focus();
}

async function onQuit() {
  try {
    await post("api/quit", {});
  } catch (e) {
    // already stopped: show the same message
  }
  clearData();  // the tab may stay open long after the server stopped
  for (const id of ["form-view", "confirm-view", "result-view", "new-chart", "quit"]) show(id, false);
  show("stopped-view", true);
}

// --- start ------------------------------------------------------------------

function init() {
  for (const node of document.querySelectorAll("[data-text]")) {
    node.textContent = t(node.dataset.text);
  }
  const footer = $("footer");
  $("footer-text").textContent = t("footer", { app: footer.dataset.appVersion, swe: footer.dataset.sweVersion });
  $("result-heading").tabIndex = -1;

  $("place").addEventListener("input", onPlaceInput);
  $("place").addEventListener("keydown", onPlaceKey);
  $("place").addEventListener("blur", () => setTimeout(closeSuggestions, 100));
  for (const id of ["date", "time"]) $(id).addEventListener("change", resetFold);
  $("place").addEventListener("input", resetFold);
  $("chart-form").addEventListener("submit", onCalculate);
  $("confirm").addEventListener("click", onConfirm);
  $("edit").addEventListener("click", onEdit);
  for (const tab of TABS) {
    $("tab-" + tab).addEventListener("click", () => selectTab(tab));
    $("tab-" + tab).addEventListener("keydown", onTabKey);
  }
  $("download-html").addEventListener("click",
    () => download(state.result.export.html, state.result.export.html_name, "text/html;charset=utf-8"));
  $("download-text").addEventListener("click",
    () => download(state.result.export.text, state.result.export.text_name, "text/plain;charset=utf-8"));
  $("download-markdown").addEventListener("click",
    () => download(state.result.export.markdown, state.result.export.markdown_name, "text/markdown;charset=utf-8"));
  $("copy-text").addEventListener("click", () => onCopy(state.result.export.text, "export-status"));
  $("copy-factsheet").addEventListener("click",
    () => onCopy(state.result.export.markdown, "factsheet-status"));
  $("new-chart").addEventListener("click", onNewChart);
  $("quit").addEventListener("click", onQuit);
}

document.addEventListener("DOMContentLoaded", init);
