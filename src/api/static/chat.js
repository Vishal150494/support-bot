"use strict";

const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const messages = document.querySelector("#messages");
const status = document.querySelector("#status");
let latestAnswerId = null;
let busy = false;

const formats = {pdf: "PDF", docx: "Word", xlsx: "Excel", csv: "CSV", md: "Markdown"};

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
    const link = element("a", citation.title);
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
  for (const segment of answer.segments) {
    node.append(element("p", segment.text));
    const links = element("ul", undefined, "sources");
    for (const citation of segment.citations) {
      const link = source(citation);
      if (link) {
        const item = element("li");
        item.append(link);
        links.append(item);
      }
    }
    if (links.childElementCount) node.append(links);
  }
  if (answer.status === "answered") {
    const actions = element("div", undefined, "actions");
    for (const [format, label] of Object.entries(formats)) {
      const button = element("button", label);
      button.type = "button";
      button.setAttribute("aria-label", "Export answer as " + label);
      button.addEventListener("click", () => send("/api/documents", {
        answer_id: answer.answer_id, format
      }, "Creating " + label + "…"));
      actions.append(button);
    }
    node.append(actions);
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
  send("/api/ask", {question: text, previous_answer_id: latestAnswerId}, "Looking up your question…");
});
