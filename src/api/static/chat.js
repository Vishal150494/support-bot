"use strict";

const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const messages = document.querySelector("#messages");
const intro = document.querySelector("#intro");
const sendButton = form.querySelector("button");
let latestAnswerId = null;
let pending = null;
let history = [];

const formats = {pdf: "PDF", docx: "Word", pptx: "PowerPoint", xlsx: "Excel", csv: "CSV", md: "markdown"};
const publishers = new Map([["zerodha", "Zerodha"], ["amfi", "AMFI"], ["sebi", "SEBI"]]);
const storageKey = "support-bot-chat";
const historyLimit = 50;

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}

function message(style) {
  intro.hidden = true;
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
  const parts = Array.from(node.children, block => {
    if (block.tagName === "OL" || block.tagName === "UL") {
      return Array.from(block.children, (item, index) =>
        (block.tagName === "OL" ? (index + 1) + "." : "-") + " " + item.textContent
      ).join("\n");
    }
    return block.textContent;
  });
  if (sources.size) {
    parts.push("Sources\n" + Array.from(sources.values(), link => link.textContent + " — " + link.href).join("\n"));
  }
  const copy = element("button", "Copy", "copy");
  copy.type = "button";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(parts.join("\n\n"));
      copy.textContent = "Copied";
    } catch {
      copy.textContent = "Couldn't copy";
    }
  });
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
  node.append(copy);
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

function validId(value) {
  return typeof value === "string" && /^[a-f0-9]{48}$/.test(value);
}

function validEntry(entry) {
  if (!entry || typeof entry !== "object") return false;
  if (["user", "error", "stopped"].includes(entry.kind)) return typeof entry.text === "string";
  if (typeof entry.message !== "string") return false;
  if (entry.kind === "document") {
    return entry.status === "refused" || (entry.status === "written" && validId(entry.document_id) &&
      typeof entry.title === "string" && typeof entry.format === "string" && Object.hasOwn(formats, entry.format));
  }
  return entry.kind === "answer" && validId(entry.answer_id) && Array.isArray(entry.segments) &&
    entry.segments.every(segment => segment && typeof segment.text === "string" &&
      (segment.kind === undefined || ["text", "bullet", "step"].includes(segment.kind)) &&
      Array.isArray(segment.citations) && segment.citations.every(citation => citation &&
        typeof citation.url === "string" && typeof citation.title === "string" &&
        typeof citation.source_domain === "string"));
}

function renderEntry(entry) {
  if (entry.kind === "answer") return showAnswer(entry);
  if (entry.kind === "document") return showDocument(entry);
  const node = message(entry.kind === "stopped" ? "assistant" : entry.kind);
  node.append(element("p", entry.text));
  return node;
}

function saveChat() {
  try {
    if (history.length) {
      sessionStorage.setItem(storageKey, JSON.stringify({entries: history, latestAnswerId}));
    } else {
      sessionStorage.removeItem(storageKey);
    }
  } catch {
    // Storage can be disabled or full.
  }
}

function addEntry(entry) {
  const node = renderEntry(entry);
  history.push(entry);
  if (history.length > historyLimit) {
    history.shift();
    messages.firstElementChild.remove();
  }
  saveChat();
  return node;
}

function restoreChat() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey));
    if (!Array.isArray(saved?.entries)) return;
    history = saved.entries.slice(-historyLimit).filter(validEntry);
    if (validId(saved.latestAnswerId)) latestAnswerId = saved.latestAnswerId;
    history.forEach(renderEntry);
    const last = history.at(-1);
    if (last?.kind === "user") putBack(last.text);
    messages.lastElementChild?.scrollIntoView({block: "nearest"});
  } catch {
    // Unavailable storage or invalid JSON leaves an empty chat.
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
  addEntry({kind: "error", text: detail});
  putBack(text);
}

function finish(request) {
  pending = null;
  request.waiting.remove();
  sendButton.type = "submit";
  sendButton.textContent = "Send";
}

function cancelRequest() {
  const request = pending;
  if (request) {
    request.controller.abort();
    finish(request);
  }
  return request;
}

async function send(text, waiting) {
  const request = {text, waiting, controller: new AbortController(), previousAnswerId: latestAnswerId};
  pending = request;
  sendButton.type = "button";
  sendButton.textContent = "Stop";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: text, previous_answer_id: request.previousAnswerId}),
      signal: request.controller.signal
    });
    if (pending !== request) return;
    if (response.status === 404 && request.previousAnswerId) {
      latestAnswerId = null;
      showError(text, "That earlier answer has expired. Ask the question again.");
      return;
    }
    const result = await response.json();
    if (pending !== request) return;
    if (!response.ok) {
      showError(text, typeof result?.message === "string" ? result.message : undefined);
    } else {
      if (!["answer", "document"].includes(result?.kind) || !validEntry(result)) {
        showError(text);
        return;
      }
      if (result.kind === "answer") latestAnswerId = result.answer_id;
      addEntry(result);
    }
  } catch {
    if (pending === request) showError(text);
  } finally {
    if (pending === request) {
      finish(request);
      messages.lastElementChild?.scrollIntoView({block: "nearest"});
    }
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || pending) return;
  const sent = addEntry({kind: "user", text});
  const waiting = element("p", "Working on it. Files can take up to two minutes.", "status");
  waiting.setAttribute("role", "status");
  sent.append(waiting);
  question.value = "";
  resizeQuestion();
  question.focus({preventScroll: true});
  sent.scrollIntoView({block: "nearest"});
  send(text, waiting);
});

question.addEventListener("input", resizeQuestion);
question.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || matchMedia("(pointer: coarse)").matches) {
    return;
  }
  event.preventDefault();
  if (!pending) form.requestSubmit();
});

sendButton.addEventListener("click", (event) => {
  if (!pending) return;
  event.preventDefault();
  const request = cancelRequest();
  addEntry({kind: "stopped", text: "Stopped."});
  putBack(request.text);
  question.focus({preventScroll: true});
  messages.lastElementChild?.scrollIntoView({block: "nearest"});
});

document.querySelector("#new-chat").addEventListener("click", () => {
  cancelRequest();
  latestAnswerId = null;
  history = [];
  saveChat();
  messages.replaceChildren();
  intro.hidden = false;
  question.value = "";
  resizeQuestion();
  question.focus({preventScroll: true});
});

restoreChat();
