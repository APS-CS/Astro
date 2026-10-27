"""Self-contained HTML page: every year's calendar embedded, no server, no network.

The browser cannot run the ephemeris, so the command line computes all years in
advance and embeds them as data. A small script lets the user pick a year and
a lead time, shows the calendar and copies it. The page's Content Security
Policy allows only its own inline style and script, pinned by hash, so the
page cannot load or send anything over the network.
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import html
import json
from typing import Dict, List, Sequence, Tuple

from ..core.timeutil import format_utc, jd_to_minute
from .events import TYPE_ORDER, Event
from .output_md import (NO_CARRY_OVER, carry_heading, eclipse_lines, header_lines,
                        notes_lines)

# --- style ------------------------------------------------------------------

_STYLE = r"""
:root {
  color-scheme: light dark;
  --bg: #f5f6fa; --card: #ffffff; --text: #1d2433; --muted: #5b6475;
  --border: #e2e5ee; --row-alt: #f8f9fc; --accent: #4f46e5; --accent-hover: #4338ca;
  --accent-text: #ffffff; --focus: #a5b4fc; --ok: #067647; --error: #b42318;
  --lunation-bg: #eef2ff; --lunation-fg: #3730a3;
  --station-bg: #fff4e5; --station-fg: #93370d;
  --ingress-bg: #e7f8f0; --ingress-fg: #05603a;
  --aspect-bg: #fdf0f7; --aspect-fg: #9e165f;
  --eclipse-bg: #1d2433; --eclipse-fg: #ffffff;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0f1320; --card: #171c2c; --text: #e6e9f2; --muted: #9aa3b5;
    --border: #2a3147; --row-alt: #1b2134; --accent: #818cf8; --accent-hover: #a5b4fc;
    --accent-text: #0f1320; --focus: #6366f1; --ok: #75e0a7; --error: #fda29b;
    --lunation-bg: #262a5c; --lunation-fg: #c7d2fe;
    --station-bg: #3d2614; --station-fg: #fdba74;
    --ingress-bg: #10342a; --ingress-fg: #75e0a7;
    --aspect-bg: #3d1630; --aspect-fg: #f9a8d4;
    --eclipse-bg: #e6e9f2; --eclipse-fg: #0f1320;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}
.page { max-width: 1100px; margin: 0 auto; padding: 32px 16px 48px; }
.site h1 { margin: 0 0 4px; font-size: 1.8rem; letter-spacing: -0.01em; }
.site p { margin: 0; color: var(--muted); }
.card {
  background: var(--card); border: 1px solid var(--border); border-radius: 14px;
  box-shadow: 0 1px 3px rgb(16 24 40 / 8%); padding: 20px; margin-top: 20px;
}
.controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-end; }
.field { display: flex; flex-direction: column; gap: 6px; }
.field label { font-size: 0.85rem; font-weight: 600; color: var(--muted); }
select, input {
  font: inherit; color: inherit; background: var(--bg); min-width: 130px;
  border: 1px solid var(--border); border-radius: 10px; padding: 9px 12px;
}
button {
  font: inherit; font-weight: 600; cursor: pointer; border: 0; border-radius: 10px;
  padding: 10px 18px; background: var(--accent); color: var(--accent-text);
}
button:hover { background: var(--accent-hover); }
button:focus-visible, select:focus-visible, input:focus-visible,
summary:focus-visible, h2:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
.hint { margin: 12px 0 0; color: var(--muted); font-size: 0.85rem; }
.error { margin: 8px 0 0; color: var(--error); font-weight: 600; }
.empty { text-align: center; color: var(--muted); padding: 36px 20px; }
.empty p { margin: 0; }
.toolbar {
  position: sticky; top: 0; z-index: 2; display: flex; flex-wrap: wrap; gap: 12px;
  align-items: center; justify-content: space-between; background: var(--card);
  margin: -20px -20px 18px; padding: 14px 20px; border-bottom: 1px solid var(--border);
  border-radius: 14px 14px 0 0;
}
.toolbar-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.copy { display: inline-flex; align-items: center; gap: 8px; font-size: 1rem; padding: 11px 20px; }
.status { font-size: 0.9rem; }
.status.ok { color: var(--ok); }
.status.fail { color: var(--error); }
.count { color: var(--muted); font-size: 0.9rem; }
h2 { margin: 0 0 12px; font-size: 1.35rem; }
.meta { display: grid; grid-template-columns: max-content 1fr; gap: 6px 18px; margin: 0 0 20px; }
.meta dt { font-weight: 600; color: var(--muted); }
.meta dd { margin: 0; }
.table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 10px; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: left; vertical-align: top; padding: 9px 12px; border-bottom: 1px solid var(--border); }
th {
  background: var(--row-alt); color: var(--muted); font-size: 0.78rem;
  text-transform: uppercase; letter-spacing: 0.05em;
}
tbody tr:nth-child(even) { background: var(--row-alt); }
tbody tr:last-child td { border-bottom: 0; }
td:first-child, td:last-child { white-space: nowrap; font-variant-numeric: tabular-nums; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }
.badge-lunation { background: var(--lunation-bg); color: var(--lunation-fg); }
.badge-station { background: var(--station-bg); color: var(--station-fg); }
.badge-ingress { background: var(--ingress-bg); color: var(--ingress-fg); }
.badge-aspect { background: var(--aspect-bg); color: var(--aspect-fg); }
.badge-eclipse { background: var(--eclipse-bg); color: var(--eclipse-fg); }
.eclipses h3 { margin: 24px 0 12px; font-size: 1.1rem; }
.eclipse-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
.eclipse { border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; background: var(--row-alt); }
.eclipse h4 { margin: 0; font-size: 1rem; }
.eclipse .when { margin: 2px 0 8px; color: var(--muted); font-size: 0.9rem; font-variant-numeric: tabular-nums; }
.eclipse dl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 12px; margin: 0; font-size: 0.9rem; }
.eclipse dt { color: var(--muted); font-weight: 600; }
.eclipse dd { margin: 0; }
.eclipse .note { grid-column: 1 / -1; }
.eclipse.wide { grid-column: 1 / -1; }
.eclipse .wide-cell { grid-column: 1 / -1; }
.places { columns: 15rem; column-gap: 28px; margin: 2px 0 0; padding-left: 18px; }
.places li { break-inside: avoid; }
.eclipse .path { line-height: 1.7; }
.carry h3, .notes h3 { margin: 24px 0 8px; font-size: 1.1rem; }
.notes ul { margin: 0; padding-left: 20px; color: var(--muted); font-size: 0.9rem; }
details { margin-top: 18px; }
summary { cursor: pointer; color: var(--muted); font-weight: 600; }
pre {
  overflow-x: auto; margin: 10px 0 0; padding: 12px; background: var(--bg);
  border: 1px solid var(--border); border-radius: 10px;
  font: 13px/1.5 ui-monospace, "Cascadia Mono", Consolas, monospace;
}
footer { margin-top: 24px; text-align: center; color: var(--muted); font-size: 0.85rem; }
.sr-only {
  position: absolute; width: 1px; height: 1px; overflow: hidden;
  clip: rect(0 0 0 0); white-space: nowrap;
}
.offscreen { position: fixed; top: 0; left: -10000px; }
@media print {
  .controls, .hint, .empty, .toolbar-actions, details, footer { display: none !important; }
  body { background: #ffffff; }
  .card { border: 0; box-shadow: none; }
}
"""

# --- behaviour --------------------------------------------------------------

_SCRIPT = r"""
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const data = JSON.parse($("calendar-data").textContent);
  const form = $("calendar-form");
  const yearInput = $("year");
  const leadInput = $("lead-days");
  const errorBox = $("form-error");
  const copyStatus = $("copy-status");
  let current = null;   // the calendar on display: {markdown, html}
  let statusTimer = 0;

  // A new element with optional text and class. Text is never parsed as HTML.
  const element = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  };

  // --- calendar text: mirrors the command line's Markdown file exactly ------

  // Publish-by date: the event's UTC date minus the lead time.
  const publishBy = (utc, lead) => new Date(Date.UTC(
    Number(utc.slice(0, 4)), Number(utc.slice(5, 7)) - 1, Number(utc.slice(8, 10)) - lead
  )).toISOString().slice(0, 10);

  // "Key: value" lines between "## Metadata" and the next blank line.
  const metadataLines = (header) => {
    const start = header.indexOf("## Metadata") + 1;
    return header.slice(start, header.indexOf("", start)).map((line) => line.slice(2));
  };

  // Column names, read from the Markdown table header line.
  const columnNames = (header) => header[header.length - 2].slice(2, -2).split(" | ");

  // After the table: "## Eclipses" with a "### title" and "- " lines per
  // eclipse, then possibly "## Notes" with one "- " line per note.
  const footerParts = (footer) => {
    const blocks = [];
    const notes = [];
    let section = "";
    footer.forEach((line) => {
      if (line.startsWith("## ")) section = line.slice(3);
      else if (section === "Eclipses" && line.startsWith("### ")) blocks.push({ title: line.slice(4), items: [] });
      else if (section === "Eclipses" && line.startsWith("- ") && blocks.length) blocks[blocks.length - 1].items.push(line.slice(2));
      else if (section === "Notes" && line.startsWith("- ")) notes.push(line.slice(2));
    });
    return { blocks, notes };
  };

  // Carry-over cut-off: 1 January next year plus the lead days, as YYYY-MM-DD.
  const carryCutoff = (year, lead) => new Date(Date.UTC(year + 1, 0, 1 + lead)).toISOString().slice(0, 10);

  const tableCells = (lead) => ([utc, kind, text, position]) =>
    [utc, text, position, data.types[kind], publishBy(utc, lead)];
  const tableLine = (cells) => "| " + cells.join(" | ") + " |";

  // Table rows plus the exact Markdown text for one year and lead time, in
  // the file's order: header, events, eclipses, carry-over table, notes.
  const build = (year, lead) => {
    const entry = data.years[year];
    const rows = entry.events.map(tableCells(lead));
    const cutoff = carryCutoff(Number(year), lead);
    const carryRows = entry.carry.filter(([utc]) => utc.slice(0, 10) < cutoff).map(tableCells(lead));
    const tableHeader = entry.header.slice(-2);
    const carryLines = entry.carryHeading.concat(carryRows.length
      ? tableHeader.concat(carryRows.map(tableLine)) : ["", data.noCarryOver]);
    const lines = entry.header.concat(rows.map(tableLine), entry.eclipses, carryLines, entry.notes);
    return { entry, rows, carryRows, markdown: lines.join("\n") + "\n" };
  };

  // A table for the clipboard copy (plain HTML, read by word processors).
  const plainTable = (head, rows) => {
    const table = element("table");
    table.setAttribute("border", "1");
    table.setAttribute("cellpadding", "4");
    const headRow = table.createTHead().insertRow();
    head.forEach((name) => headRow.append(element("th", name)));
    const body = table.createTBody();
    rows.forEach((cells) => {
      const tr = body.insertRow();
      cells.forEach((value) => { tr.insertCell().textContent = value; });
    });
    return table;
  };

  // Formatted copy for word processors and e-mail, built as DOM nodes so
  // that every value is escaped when serialised.
  const clipboardHtml = (title, meta, head, rows, { blocks, notes }, carry) => {
    const root = element("div");
    root.append(element("h2", title));
    const list = element("ul");
    meta.forEach((line) => list.append(element("li", line)));
    root.append(list, plainTable(head, rows));
    if (blocks.length) root.append(element("h3", "Eclipses"));
    blocks.forEach(({ title: heading, items }) => {
      const details = element("ul");
      items.forEach((item) => details.append(element("li", item)));
      root.append(element("h4", heading), details);
    });
    root.append(element("h3", carry.title),
                carry.rows.length ? plainTable(head, carry.rows) : element("p", data.noCarryOver));
    if (notes.length) {
      const noteList = element("ul");
      notes.forEach((note) => noteList.append(element("li", note)));
      root.append(element("h3", "Notes"), noteList);
    }
    return root.innerHTML;
  };

  // One card per eclipse: type, time of maximum and the detail lines. A card
  // listing countries spans the full width, with the countries in columns.
  // (Natural Earth names contain no commas; a comma would only split the
  // display here, never the copied text.)
  const LIST_ITEMS = ["Totality visible from", "Countries", "Seas"];
  const eclipseCard = ({ title: heading, items }) => {
    const [type, when] = heading.split(" — ");
    const card = element("article", undefined, "eclipse");
    const list = element("dl");
    items.forEach((item) => {
      const cut = item.indexOf(": ");
      const key = item.slice(0, cut);
      const value = item.slice(cut + 2);
      if (cut < 0) {
        list.append(element("dd", item, "note"));
      } else if (LIST_ITEMS.includes(key) && value !== "none") {
        const places = element("ul", undefined, "places");
        value.split(", ").forEach((place) => places.append(element("li", place)));
        const cell = element("dd", undefined, "wide-cell");
        cell.append(places);
        list.append(element("dt", key, "wide-cell"), cell);
        card.classList.add("wide");
      } else if (key === "Path") {
        list.append(element("dt", key, "wide-cell"), element("dd", value, "wide-cell path"));
        card.classList.add("wide");
      } else {
        list.append(element("dt", item.slice(0, cut)), element("dd", item.slice(cut + 2)));
      }
    });
    card.append(element("h4", type), element("p", when, "when"), list);
    return card;
  };

  // --- display --------------------------------------------------------------

  // Fill one of the page's tables: column headings and rows, with the type
  // shown as a coloured label.
  const fillTable = (headRow, body, head, rows) => {
    const typeColumn = head.indexOf("Type");
    headRow.replaceChildren(...head.map((name) => {
      const th = element("th", name);
      th.scope = "col";
      return th;
    }));
    body.replaceChildren(...rows.map((cells) => {
      const tr = element("tr");
      cells.forEach((value, col) => {
        const td = element("td");
        if (col === typeColumn) td.append(element("span", value, "badge badge-" + value.toLowerCase()));
        else td.textContent = value;
        tr.append(td);
      });
      return tr;
    }));
  };

  const show = (year, lead) => {
    const { entry, rows, carryRows, markdown } = build(year, lead);
    const title = entry.header[0].slice(2);
    const meta = metadataLines(entry.header);
    const head = columnNames(entry.header);
    const carry = { title: entry.carryHeading[1].slice(3), rows: carryRows };

    $("result-title").textContent = title;
    $("table-caption").textContent = "Events in " + year;
    $("event-count").textContent = rows.length + " events";
    $("metadata").replaceChildren(...meta.flatMap((line) => {
      const cut = line.indexOf(": ");
      return [element("dt", line.slice(0, cut)), element("dd", line.slice(cut + 2))];
    }));
    fillTable($("events-head"), $("events-body"), head, rows);
    $("carry-title").textContent = carry.title;
    fillTable($("carry-head"), $("carry-body"), head, carryRows);
    $("carry-table").hidden = carryRows.length === 0;
    $("carry-empty").textContent = data.noCarryOver;
    $("carry-empty").hidden = carryRows.length > 0;
    const parts = footerParts(entry.eclipses.concat(entry.notes));
    $("eclipse-list").replaceChildren(...parts.blocks.map(eclipseCard));
    $("eclipses").hidden = parts.blocks.length === 0;
    $("notes-list").replaceChildren(...parts.notes.map((note) => element("li", note)));
    $("notes").hidden = parts.notes.length === 0;
    $("plain-text").textContent = markdown;
    current = { markdown, html: clipboardHtml(title, meta, head, rows, parts, carry) };
    copyStatus.textContent = "";
    $("empty-state").hidden = true;
    $("result").hidden = false;
  };

  // --- copy all text --------------------------------------------------------

  // Last resort for browsers without the asynchronous clipboard interface.
  const legacyCopy = (text) => {
    const area = element("textarea", undefined, "offscreen");
    area.value = text;
    area.setAttribute("readonly", "");
    document.body.append(area);
    area.select();
    const copied = document.execCommand("copy");
    area.remove();
    if (!copied) throw new Error("copy refused");
  };

  // Table and plain text together, then plain text alone, then the old command.
  const writeClipboard = async ({ markdown, html }) => {
    if (navigator.clipboard && window.ClipboardItem) {
      try {
        await navigator.clipboard.write([new ClipboardItem({
          "text/plain": new Blob([markdown], { type: "text/plain" }),
          "text/html": new Blob([html], { type: "text/html" }),
        })]);
        return;
      } catch (err) { /* fall through to the next method */ }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(markdown);
        return;
      } catch (err) { /* fall through to the next method */ }
    }
    legacyCopy(markdown);
  };

  const setStatus = (text, kind) => {
    copyStatus.textContent = text;
    copyStatus.className = "status " + kind;
    clearTimeout(statusTimer);
    if (kind === "ok") statusTimer = setTimeout(() => { copyStatus.textContent = ""; }, 4000);
  };

  $("copy-all").addEventListener("click", async () => {
    if (!current) return;
    try {
      await writeClipboard(current);
      setStatus("Copied: metadata and all events are on the clipboard.", "ok");
    } catch (err) {
      $("plain").open = true;
      setStatus("The browser blocked copying. Select the text below and copy it manually.", "fail");
    }
  });

  // --- form and start-up ----------------------------------------------------

  const inRange = (year) => Number.isInteger(year) && year >= data.first && year <= data.last;
  const parseLead = (text) =>
    /^[0-9]{1,3}$/.test(text) && Number(text) <= data.maxLeadDays ? Number(text) : null;

  const create = (year, lead) => {
    show(year, lead);
    // Keep the address in step, so a calendar can be bookmarked or linked.
    try {
      history.replaceState(null, "", "#year=" + year + "&lead=" + lead);
    } catch (err) { /* some browsers refuse this for local files */ }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const lead = parseLead(leadInput.value.trim());
    if (lead === null) {
      errorBox.textContent = "Lead days must be a whole number from 0 to " + data.maxLeadDays + ".";
      errorBox.hidden = false;
      leadInput.focus();
      return;
    }
    errorBox.hidden = true;
    create(Number(yearInput.value), lead);
    $("result-title").focus();
  });

  // Fill the year list, then honour a link such as #year=2027&lead=7.
  for (let year = data.first; year <= data.last; year++) {
    yearInput.append(element("option", String(year)));
  }
  leadInput.max = String(data.maxLeadDays);
  const params = new URLSearchParams(location.hash.slice(1));
  const linkedYear = Number(params.get("year"));
  const linkedLead = parseLead(params.get("lead") || "");
  const thisYear = new Date().getUTCFullYear();
  yearInput.value = String(inRange(linkedYear) ? linkedYear : inRange(thisYear) ? thisYear : data.first);
  leadInput.value = String(linkedLead === null ? data.leadDays : linkedLead);
  if (inRange(linkedYear)) create(linkedYear, Number(leadInput.value));
})();
"""

# --- page -------------------------------------------------------------------

_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="%%CSP%%">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Astrological Event Calendar</title>
<style>%%STYLE%%</style>
</head>
<body>
<div class="page">
  <header class="site">
    <h1>Astrological Event Calendar</h1>
    <p>Events for content planning · Swiss Ephemeris (Moshier) · tropical zodiac · all times in UTC</p>
  </header>

  <section class="card" aria-label="Create a calendar">
    <form id="calendar-form" class="controls" novalidate>
      <div class="field">
        <label for="year">Year</label>
        <select id="year" name="year"></select>
      </div>
      <div class="field">
        <label for="lead-days">Lead days</label>
        <input id="lead-days" name="lead-days" type="number" inputmode="numeric" min="0" step="1" aria-describedby="lead-hint">
      </div>
      <button type="submit">Create calendar</button>
    </form>
    <p id="lead-hint" class="hint">Publish by = event date minus lead days.</p>
    <p id="form-error" class="error" role="alert" hidden></p>
  </section>

  <section id="empty-state" class="card empty">
    <p>Choose a year and click <strong>Create calendar</strong>.</p>
  </section>

  <section id="result" class="card" aria-labelledby="result-title" hidden>
    <div class="toolbar">
      <div class="toolbar-actions">
        <button type="button" id="copy-all" class="copy">
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
          Copy all text
        </button>
        <span id="copy-status" class="status" role="status" aria-live="polite"></span>
      </div>
      <span id="event-count" class="count"></span>
    </div>
    <h2 id="result-title" tabindex="-1"></h2>
    <dl id="metadata" class="meta"></dl>
    <div class="table-wrap">
      <table>
        <caption id="table-caption" class="sr-only"></caption>
        <thead><tr id="events-head"></tr></thead>
        <tbody id="events-body"></tbody>
      </table>
    </div>
    <section id="eclipses" class="eclipses" aria-labelledby="eclipses-title" hidden>
      <h3 id="eclipses-title">Eclipses</h3>
      <div id="eclipse-list" class="eclipse-grid"></div>
    </section>
    <section class="carry" aria-labelledby="carry-title">
      <h3 id="carry-title"></h3>
      <div id="carry-table" class="table-wrap">
        <table>
          <thead><tr id="carry-head"></tr></thead>
          <tbody id="carry-body"></tbody>
        </table>
      </div>
      <p id="carry-empty" class="hint" hidden></p>
    </section>
    <section id="notes" class="notes" aria-labelledby="notes-title" hidden>
      <h3 id="notes-title">Notes</h3>
      <ul id="notes-list"></ul>
    </section>
    <details id="plain">
      <summary>Show as plain text</summary>
      <pre id="plain-text"></pre>
    </details>
  </section>

  <noscript><p class="card">This page needs JavaScript to show the calendars.</p></noscript>
  <footer>Generated %%GENERATED%% · Swiss Ephemeris (Moshier), pyswisseph %%VERSION%% · Works offline and makes no network connections.</footer>
</div>
<script id="calendar-data" type="application/json">%%DATA%%</script>
<script>%%SCRIPT%%</script>
</body>
</html>
"""

# Characters that could end the data <script> element early or open a comment
# inside it. JSON allows any character as a \\uXXXX escape, so they are
# written that way (chr(92) is the backslash).
_JSON_ESCAPES = {ord(c): chr(92) + "u%04x" % ord(c) for c in "<>&"}


def _csp_source(text: str) -> str:
    """CSP source expression that allows exactly this inline text."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return "'sha256-%s'" % base64.b64encode(digest).decode("ascii")


def _rows(events: Sequence[Event]) -> List[list]:
    """Compact table rows [UTC, type index, event, position]."""
    return [[format_utc(jd_to_minute(e.jd)), TYPE_ORDER.index(e.kind), e.text, e.position]
            for e in events]


def render_page(years: Dict[int, Tuple[List[Event], List[Event]]], generated: _dt.datetime,
                pyswisseph_version: str, lead_days: int, max_lead_days: int,
                sources: Sequence[str] = (), geo_used: bool = False) -> str:
    """The complete page. years maps consecutive years to (events, carry-over
    events up to the longest lead time), both sorted."""
    if not years or sorted(years) != list(range(min(years), max(years) + 1)):
        raise ValueError("years must be a non-empty run of consecutive years")

    # Per year: the Markdown pieces that do not depend on the lead time
    # (shared with output_md, so the copied text matches the file) and the
    # table rows; the script adds the publish-by dates and cuts the
    # carry-over table for the lead time chosen.
    payload = {
        "first": min(years),
        "last": max(years),
        "leadDays": lead_days,
        "maxLeadDays": max_lead_days,
        "types": list(TYPE_ORDER),
        "noCarryOver": NO_CARRY_OVER,
        "years": {
            str(year): {
                "header": header_lines(year, events, generated, pyswisseph_version, sources),
                "events": _rows(events),
                "eclipses": eclipse_lines(events),
                "carryHeading": carry_heading(year),
                "carry": _rows(carry),
                "notes": notes_lines(geo_used),
            }
            for year, (events, carry) in sorted(years.items())
        },
    }
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    data = data.translate(_JSON_ESCAPES)

    # Nothing but the page's own style and script may run, and nothing may be
    # fetched, framed, submitted or used as a base for relative addresses.
    csp = "; ".join((
        "default-src 'none'",
        "style-src " + _csp_source(_STYLE),
        "script-src " + _csp_source(_SCRIPT),
        "base-uri 'none'",
        "form-action 'none'",
    ))

    # Plain token replacement, since the style and script contain braces. The
    # data goes in last, so nothing in it can be mistaken for a token.
    page = _TEMPLATE
    for token, value in (("%%CSP%%", csp),
                         ("%%STYLE%%", _STYLE),
                         ("%%SCRIPT%%", _SCRIPT),
                         ("%%GENERATED%%", html.escape(format_utc(generated))),
                         ("%%VERSION%%", html.escape(pyswisseph_version)),
                         ("%%DATA%%", data)):
        page = page.replace(token, value)
    return page
