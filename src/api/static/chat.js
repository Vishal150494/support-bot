"use strict";

const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const messages = document.querySelector("#messages");
const status = document.querySelector("#status");
let latestAnswerId = null;
let busy = false;

const formats = {pdf: "PDF", docx: "Word", pptx: "PowerPoint", xlsx: "Excel", csv: "CSV", md: "markdown"};
const publishers = new Map([["zerodha", "Zerodha"], ["amfi", "AMFI"], ["sebi", "SEBI"]]);

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function message(style) {
  document.querySelector("#intro").hidden = true;
  const node = element("article", undefined, "message " + style);
  messages.append(node);
  return node;
}

function source(citation) {
  try {
    const url = new URL(citation.url);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    const publisher = publishers.get(citation.source_domain) || citation.source_domain;
    const link = element("a", publisher ? publisher + " · " + citation.title : citation.title);
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  } catch {
    return null;
  }
}

function showAnswer(answer) {
  latestAnswerId = answer.answer_id;
  const node = message("assistant");
  if (answer.message) node.append(element("p", answer.message));
  const sources = new Map();
  let previousKind, group, count;
  for (const segment of answer.segments) {
    for (const citation of segment.citations) {
      const link = source(citation);
      if (link && !sources.has(link.href)) sources.set(link.href, link);
    }
    const kind = segment.kind || "text";
    if (previousKind !== kind || (kind === "text" && count === 3)) {
      group = element(kind === "text" ? "p" : kind === "step" ? "ol" : "ul");
      node.append(group);
      count = 0;
    }
    if (kind === "text") {
      group.textContent += (count ? " " : "") + segment.text;
    } else {
      group.append(element("li", segment.text));
    }
    count++;
    previousKind = kind;
  }
  if (sources.size) {
    const section = element("div", undefined, "sources");
    section.append(element("p", "Sources"));
    const links = element("ul");
    for (const link of sources.values()) {
      const item = element("li");
      item.append(link);
      links.append(item);
    }
    section.append(links);
    node.append(section);
  }
}

function showDocument(documentResult) {
  const node = message("assistant");
  if (documentResult.status === "written" && documentResult.document_id) {
    node.append(element("p", documentResult.title));
    const label = formats[documentResult.format];
    const download = element("a", "Download " + label);
    download.href = "/api/documents/" + encodeURIComponent(documentResult.document_id);
    node.append(download);
  } else {
    node.append(element("p", documentResult.message));
  }
}

async function send(path, body, waiting) {
  if (busy) return;
  busy = true;
  status.textContent = waiting;
  document.querySelectorAll("button").forEach((button) => { button.disabled = true; });
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body)
    });
    const result = await response.json();
    if (!response.ok) {
      message("error").append(element("p", result.message || "The request failed. Please try again."));
    } else if (result.kind === "document") {
      showDocument(result);
    } else {
      showAnswer(result);
    }
  } catch {
    message("error").append(element("p", "The request failed. Please try again."));
  } finally {
    busy = false;
    status.textContent = "";
    document.querySelectorAll("button").forEach((button) => { button.disabled = false; });
    messages.lastElementChild?.scrollIntoView({block: "nearest"});
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || busy) return;
  message("user").append(element("p", text));
  question.value = "";
  const couldRequestFile = latestAnswerId || /\b(pdf|word|docx|powerpoint|pptx?|slides|presentation|excel|xlsx|csv|md|markdown|spreadsheet|file|document|artifact|download)\b/i.test(text);
  const waiting = couldRequestFile ? "Preparing your file. This can take up to two minutes." : "Looking up your question…";
  send("/api/ask", {question: text, previous_answer_id: latestAnswerId}, waiting);
});
