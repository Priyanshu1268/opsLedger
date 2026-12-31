import React from "react";

/**
 * Lightweight, XSS-safe Markdown renderer (zero dangerouslySetInnerHTML).
 * Handles headings, blockquotes, bullet/numbered lists, bold, italic, and inline code.
 */
function renderInline(text) {
  const parts = [];
  const regex = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let lastIndex = 0;
  let match;
  let key = 0;
  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) parts.push(text.slice(lastIndex, match.index));
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      parts.push(
        <strong key={key++} className="font-semibold text-slate-900 dark:text-zinc-50">
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      parts.push(
        <code
          key={key++}
          className="rounded bg-slate-200/75 px-1 py-0.5 font-mono text-[11px] text-indigo-700 dark:bg-zinc-800 dark:text-indigo-300"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("*") && token.endsWith("*")) {
      parts.push(
        <em key={key++} className="italic">
          {token.slice(1, -1)}
        </em>
      );
    }
    lastIndex = match.index + token.length;
  }
  if (lastIndex < text.length) parts.push(text.slice(lastIndex));
  return parts;
}

export function MarkdownView({ content }) {
  const lines = String(content || "").split("\n");
  const elements = [];
  let listItems = [];
  let listType = null;

  const flushList = (keyBase) => {
    if (!listItems.length) return;
    if (listType === "ol") {
      elements.push(
        <ol key={`ol-${keyBase}`} className="my-1.5 list-decimal space-y-1 pl-5 text-[13px] leading-relaxed">
          {listItems.map((item, i) => (
            <li key={i}>{renderInline(item)}</li>
          ))}
        </ol>
      );
    } else {
      elements.push(
        <ul key={`ul-${keyBase}`} className="my-1.5 list-disc space-y-1 pl-5 text-[13px] leading-relaxed">
          {listItems.map((item, i) => (
            <li key={i}>{renderInline(item)}</li>
          ))}
        </ul>
      );
    }
    listItems = [];
    listType = null;
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(idx);
      return;
    }
    if (line.startsWith("### ")) {
      flushList(idx);
      elements.push(
        <h4 key={idx} className="mb-1 mt-2 text-sm font-semibold text-slate-900 dark:text-zinc-50">
          {renderInline(line.slice(4))}
        </h4>
      );
    } else if (line.startsWith("## ")) {
      flushList(idx);
      elements.push(
        <h3 key={idx} className="mb-1.5 mt-2.5 text-sm font-bold text-slate-900 dark:text-zinc-50">
          {renderInline(line.slice(3))}
        </h3>
      );
    } else if (line.startsWith("> ")) {
      flushList(idx);
      elements.push(
        <div
          key={idx}
          className="my-2 rounded-lg border-l-2 border-amber-500 bg-amber-50/80 px-3 py-2 text-xs text-amber-900 dark:bg-amber-500/10 dark:text-amber-200"
        >
          {renderInline(line.slice(2))}
        </div>
      );
    } else if (line.startsWith("- ") || line.startsWith("* ")) {
      if (listType && listType !== "ul") flushList(idx);
      listType = "ul";
      listItems.push(line.slice(2));
    } else if (/^\d+\.\s+/.test(line)) {
      if (listType && listType !== "ol") flushList(idx);
      listType = "ol";
      listItems.push(line.replace(/^\d+\.\s+/, ""));
    } else {
      flushList(idx);
      elements.push(
        <p key={idx} className="my-1 text-[13px] leading-relaxed">
          {renderInline(line)}
        </p>
      );
    }
  });
  flushList("end");

  return <div className="space-y-0.5">{elements}</div>;
}
