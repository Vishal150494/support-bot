"use strict";

const form = document.querySelector("#composer");
const question = document.querySelector("#question");
const messages = document.querySelector("#messages");
const status = document.querySelector("#status");
let latestAnswerId = null;
let busy = false;
let answerNumber = 0;

const formats = {pdf: "PDF", docx: "Word", pptx: "PowerPoint", xlsx: "Excel", csv: "CSV", md: "markdown"};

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
  const sourcePrefix = "answer-" + (++answerNumber) + "-source-";
  const node = message("assistant");
  if (answer.message) node.append(element("p", answer.message));
  const sources = new Map();
  const groups = [];
  for (const segment of answer.segments) {
    const numbers = new Set();
    for (const citation of segment.citations) {
      const link = source(citation);
      if (!link) continue;
      if (!sources.has(link.href)) sources.set(link.href, {number: sources.size + 1, link});
      numbers.add(sources.get(link.href).number);
    }
    const kind = segment.kind || "text";
    if (groups.at(-1)?.kind !== kind) groups.push({kind, segments: []});
    groups.at(-1).segments.push({text: segment.text, numbers: [...numbers].sort((a, b) => a - b)});
  }

  function references(target, numbers) {
    for (const number of numbers) {
      const anchor = element("a", "[" + number + "]");
      anchor.href = "#" + sourcePrefix + number;
      target.append(" ", anchor);
    }
  }

  for (const group of groups) {
    if (group.kind !== "text") {
      const list = element(group.kind === "step" ? "ol" : "ul");
      for (const segment of group.segments) {
        const item = element("li", segment.text);
        references(item, segment.numbers);
        list.append(item);
      }
      node.append(list);
      continue;
    }
    const sentences = group.segments.flatMap(segment =>
      segment.text.split(/(?<=[.!?])\s+/).map(text => ({text, numbers: segment.numbers}))
    );
    for (let start = 0; start < sentences.length; start += 3) {
      const para = element("p");
      const part = sentences.slice(start, start + 3);
      part.forEach((sentence, index) => {
        if (index) para.append(" ");
        para.append(sentence.text);
        if (sentence.numbers.join() !== part[index + 1]?.numbers.join()) references(para, sentence.numbers);
      });
      node.append(para);
    }
  }
  if (sources.size) {
    node.append(element("p", "Sources"));
    const list = element("ol", undefined, "sources");
    for (const {number, link} of sources.values()) {
      const item = element("li");
      item.id = sourcePrefix + number;
      item.append(link);
      list.append(item);
    }
    node.append(list);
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
