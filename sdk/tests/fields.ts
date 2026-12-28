/** A page with every kind of field somebody can type into. */
export const PAGE = `<!doctype html><meta charset="utf-8"><title>Fields</title><style>* { margin: 4px } #far { position: absolute; left: 500px; top: 400px }</style>
<form action="/next" id="form"><label>Name <input id="text"></label><input id="search" type="search"><input id="email" type="email"><input id="tel" type="tel"><input id="url" type="url">
<input id="number" type="number"><textarea id="area"></textarea><div id="rich" contenteditable>x</div>
<input id="password" type="password"><input id="shown" type="password"><input id="once" autocomplete="One-Time-Code"><input id="card" autocomplete="billing cc-number">
<input id="marked" data-sentinel-secret><button id="button" type="button">b</button><button id="send">send</button></form>
<div id="open"></div><x-closed id="closed" tabindex="0"></x-closed><a id="far" href="/next">next</a>
<div style="position: absolute; left: 500px; top: 450px"><div data-sentinel-secret><div id="wrapped"></div><button id="pad" type="button">7</button></div>
<div id="around" contenteditable>x<x-inner id="inner" tabindex="0"></x-inner></div><input id="dots" style="-webkit-text-security: disc"></div>
<script>
  document.querySelector("#open").attachShadow({ mode: "open" }).innerHTML = '<input type="password"><input type="text">';
  const root = document.querySelector("#closed").attachShadow({ mode: "closed" }); root.innerHTML = '<input type="password">';
  document.querySelector("#wrapped").attachShadow({ mode: "open" }).innerHTML = "<input>";
  const inner = document.querySelector("#inner").attachShadow({ mode: "closed" }); inner.innerHTML = '<input type="password">';
  window.focusInner = () => inner.firstChild.focus();
  window.focusClosed = () => root.firstChild.focus();
</script>
<script type="module">import { start } from "/sentinel/browser.js"; window.sentinel = start(); window.again = start(); window.ready = true;</script>`;
