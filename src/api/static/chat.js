"use strict";

const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const messages = document.querySelector("#messages");
const sendButton = form.querySelector("button");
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

function resizeQuestion() {
  question.style.height = "auto";
  question.style.height = (question.scrollHeight + question.offsetHeight - question.clientHeight) + "px";
}

function putBack(text) {
  if (!question.value) {
    question.value = text;
    resizeQuestion();
  }
}

function showError(text, detail = "The request failed. Please try again.") {
  message("error").append(element("p", detail));
  putBack(text);
}

async function send(text, waiting) {
  busy = true;
  sendButton.disabled = true;
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: text, previous_answer_id: latestAnswerId})
    });
    const result = await response.json();
    if (!response.ok) {
      showError(text, result.message || undefined);
    } else if (result.kind === "document") {
      showDocument(result);
    } else {
      showAnswer(result);
    }
  } catch {
    showError(text);
  } finally {
    busy = false;
    waiting.remove();
    sendButton.disabled = false;
    messages.lastElementChild?.scrollIntoView({block: "nearest"});
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || busy) return;
  const sent = message("user");
  const waiting = element("p", "Working on it. Files can take up to two minutes.", "status");
  waiting.setAttribute("role", "status");
  sent.append(element("p", text), waiting);
  question.value = "";
  resizeQuestion();
  question.focus({preventScroll: true});
  sent.scrollIntoView({block: "nearest"});
  send(text, waiting);
});

question.addEventListener("input", resizeQuestion);
question.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || matchMedia("(any-pointer: coarse)").matches) {
    return;
  }
  event.preventDefault();
  if (!busy) form.requestSubmit();
});
