"use client";

import { useEffect } from "react";

const MAP: Record<string, string> = {
  "0": "٠", "1": "١", "2": "٢", "3": "٣", "4": "٤",
  "5": "٥", "6": "٦", "7": "٧", "8": "٨", "9": "٩",
};
const SKIP = new Set(["SCRIPT", "STYLE", "INPUT", "TEXTAREA", "CODE", "PRE"]);

function convertText(node: Text) {
  const v = node.nodeValue;
  if (!v || !/[0-9]/.test(v)) return;
  const parent = node.parentElement;
  if (parent && SKIP.has(parent.tagName)) return;
  node.nodeValue = v.replace(/[0-9]/g, (d) => MAP[d]);
}

function convertTree(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) {
    convertText(root as Text);
    return;
  }
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  const el = root as Element;
  if (SKIP.has(el.tagName)) return;
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n = walker.nextNode();
  while (n) {
    convertText(n as Text);
    n = walker.nextNode();
  }
}

/** يوحّد كل الأرقام الظاهرة في الواجهة إلى أرقام عربية-هندية (بدون لمس الحقول أو الكود). */
export default function ArabicDigits() {
  useEffect(() => {
    convertTree(document.body);
    const obs = new MutationObserver((mutations) => {
      for (const m of mutations) {
        if (m.type === "characterData") convertText(m.target as Text);
        else m.addedNodes.forEach((node) => convertTree(node));
      }
    });
    obs.observe(document.body, { childList: true, subtree: true, characterData: true });
    return () => obs.disconnect();
  }, []);
  return null;
}
