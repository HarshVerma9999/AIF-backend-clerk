"""Local preview of a Design-canvas artboard (.dc.html) for checking layout by eye.

It emulates just enough of the artboard runtime (holes, sc-if, sc-for, events,
state) to draw the page in headless Chrome, then saves a screenshot and reports
overflow. It is a checking tool only; the real canvas uses its own runtime.

usage: python3 render.py <file.dc.html> <out.png> [width] [height] [wait_ms] [click-selector-text ...]
"""
import os
import sys

from playwright.sync_api import sync_playwright

# Fonts come from "npm install" in this folder (see package.json), or set FONTS_DIR.
FONTS = os.environ.get("FONTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "node_modules", "@fontsource"))
FAMILIES = (("Atkinson Hyperlegible Next", "atkinson-hyperlegible-next"),
            ("Atkinson Hyperlegible Mono", "atkinson-hyperlegible-mono"))


def font_css():
    css = []
    for fam, pkg in FAMILIES:
        for w in (400, 500, 600, 700, 800):
            f = f"{FONTS}/{pkg}/files/{pkg}-latin-{w}-normal.woff2"
            if os.path.exists(f):
                css.append(f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;"
                           f"src:url('file://{f}') format('woff2');}}")
    return "\n".join(css)


SHIM = r"""
class DCLogic {
  constructor(props) { this.props = props || {}; this.state = {}; }
  setState(u) {
    const s = typeof u === 'function' ? u(this.state, this.props) : u;
    this.state = Object.assign({}, this.state, s);
    if (window.__dcRender) window.__dcRender();
  }
  forceUpdate() { if (window.__dcRender) window.__dcRender(); }
}
window.DCLogic = DCLogic;
window.__dcErrors = [];
window.addEventListener('error', (e) => window.__dcErrors.push(String(e.message)));
document.addEventListener('DOMContentLoaded', () => {
  const host = document.querySelector('x-dc');
  const scriptEl = document.querySelector('script[type="text/x-dc"]');
  const decl = JSON.parse(scriptEl.getAttribute('data-props') || '{}');
  const props = {};
  for (const k in decl) if (k[0] !== '$' && decl[k] && 'default' in decl[k]) props[k] = decl[k].default;
  const Component = new Function('DCLogic', scriptEl.textContent + '\n;return Component;')(DCLogic);
  const inst = new Component(props);
  inst.props = props;
  const tpl = document.createElement('template');
  tpl.innerHTML = host.innerHTML;
  const helmet = tpl.content.querySelector('helmet');
  if (helmet) { document.head.append(...helmet.childNodes); helmet.remove(); }
  const out = document.createElement('div');
  out.id = 'dc-out';
  host.replaceWith(out);
  const HOLE = /\{\{([^}]+)\}\}/g, WHOLE = /^\s*\{\{([^}]+)\}\}\s*$/;
  const missing = new Set();
  function lookup(path, scopes) {
    path = path.trim();
    if (path === 'true') return true;
    if (path === 'false') return false;
    if (/^-?\d+(\.\d+)?$/.test(path)) return Number(path);
    if (!/^[\w$]+(\.[\w$]+)*$/.test(path)) { missing.add('EXPR:' + path); return undefined; }
    const parts = path.split('.');
    for (let i = scopes.length - 1; i >= 0; i--) {
      if (scopes[i] && parts[0] in scopes[i]) {
        let v = scopes[i];
        for (const p of parts) { if (v == null) return undefined; v = v[p]; }
        if (v === undefined) missing.add(path);
        return v;
      }
    }
    missing.add(path);
    return undefined;
  }
  const EVENTS = { onclick: 'click', onchange: 'input', oninput: 'input', onsubmit: 'submit', onmouseenter: 'mouseenter', onmouseleave: 'mouseleave', onkeydown: 'keydown', onfocus: 'focus', onblur: 'blur' };
  function build(node, scopes, parent) {
    if (node.nodeType === 3) {
      parent.append(document.createTextNode(node.nodeValue.replace(HOLE, (_, p) => { const v = lookup(p, scopes); return v == null ? '' : String(v); })));
      return;
    }
    if (node.nodeType !== 1) return;
    const tag = node.localName;
    if (tag === 'sc-if') {
      const raw = node.getAttribute('value') || '';
      const m = WHOLE.exec(raw);
      if (m ? lookup(m[1], scopes) : raw) node.childNodes.forEach((c) => build(c, scopes, parent));
      return;
    }
    if (tag === 'sc-for') {
      const m = WHOLE.exec(node.getAttribute('list') || '');
      const list = (m ? lookup(m[1], scopes) : []) || [];
      const as = node.getAttribute('as') || 'item';
      list.forEach((item, i) => { const sc = scopes.concat([{ [as]: item, $index: i }]); node.childNodes.forEach((c) => build(c, sc, parent)); });
      return;
    }
    const el = document.createElementNS(node.namespaceURI, tag);
    for (const a of Array.from(node.attributes)) {
      const m = WHOLE.exec(a.value);
      const lname = a.name.toLowerCase();
      if (m) {
        const v = lookup(m[1], scopes);
        if (lname in EVENTS) { if (typeof v === 'function') el.addEventListener(EVENTS[lname], v); continue; }
        if (v === false || v == null) continue;
        if (lname === 'value') { el.setAttribute('value', String(v)); el.__value = v; continue; }
        if (lname === 'style' && typeof v === 'object') { Object.assign(el.style, v); continue; }
        el.setAttribute(a.name, v === true ? '' : String(v));
      } else {
        el.setAttribute(a.name, a.value.replace(HOLE, (_, p) => { const v = lookup(p, scopes); return v == null ? '' : String(v); }));
      }
    }
    parent.append(el);
    node.childNodes.forEach((c) => build(c, scopes, el));
    if (el.__value !== undefined && 'value' in el) el.value = el.__value;
  }
  window.__dcRender = () => {
    const vals = inst.renderVals();
    const frag = document.createDocumentFragment();
    tpl.content.childNodes.forEach((c) => build(c, [vals], frag));
    out.textContent = '';
    out.append(frag);
    window.__dcMissing = Array.from(missing);
  };
  window.__dcRender();
  if (inst.componentDidMount) inst.componentDidMount();
});
"""

REPORT = r"""
() => {
  const out = [];
  const vw = document.documentElement.clientWidth;
  for (const el of document.querySelectorAll('#dc-out *')) {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const clipsX = ['hidden', 'clip'].includes(cs.overflowX);
    const label = (el.textContent || '').trim().slice(0, 50);
    if (el.scrollWidth > el.clientWidth + 1 && (clipsX || cs.textOverflow === 'ellipsis') && cs.overflowX !== 'auto')
      out.push('CLIPPED-X ' + el.localName + ' "' + label + '" ' + el.scrollWidth + '>' + el.clientWidth);
    if (el.scrollHeight > el.clientHeight + 1 && ['hidden', 'clip'].includes(cs.overflowY))
      out.push('CLIPPED-Y ' + el.localName + ' "' + label + '" ' + el.scrollHeight + '>' + el.clientHeight);
    if (r.right > vw + 1 && cs.position !== 'fixed') {
      let p = el.parentElement, scrolled = false;
      while (p) { const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden') { scrolled = true; break; } p = p.parentElement; }
      if (!scrolled) out.push('OFF-RIGHT ' + el.localName + ' "' + label + '" right=' + Math.round(r.right));
    }
  }
  return { docHeight: document.documentElement.scrollHeight, docWidth: document.documentElement.scrollWidth,
           issues: Array.from(new Set(out)).slice(0, 40), missing: window.__dcMissing || [], errors: window.__dcErrors || [],
           fonts: Array.from(document.fonts).filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.weight) };
}
"""


def main():
    src, out = sys.argv[1], sys.argv[2]
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1440
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 900
    wait = int(sys.argv[5]) if len(sys.argv) > 5 else 400
    clicks = sys.argv[6:]
    html = open(src, encoding="utf-8").read()
    marker = '<script src="./support.js"></script>'
    if marker not in html:
        raise SystemExit("support.js head line missing or changed")
    html = html.replace(marker, f"<style>{font_css()}</style><script>{SHIM}</script>")
    harness = os.path.join(os.path.dirname(os.path.abspath(out)), "_harness_" + os.path.basename(src) + ".html")
    open(harness, "w", encoding="utf-8").write(html)
    with sync_playwright() as p:
        chrome = os.environ.get("CHROME") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"]) if chrome else p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
        logs = []
        page.on("console", lambda m: logs.append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: logs.append("PAGEERROR " + str(e)))
        page.goto("file://" + harness)
        page.wait_for_timeout(wait)
        for text in clicks:
            if text.startswith("button:"):
                page.get_by_role("button", name=text[7:], exact=True).first.click()
            else:
                page.get_by_text(text, exact=False).first.click()
            page.wait_for_timeout(250)
        rep = page.evaluate(REPORT)
        page.screenshot(path=out, full_page=True)
        browser.close()
    print("doc:", rep["docWidth"], "x", rep["docHeight"], "| fonts:", ", ".join(sorted(set(rep["fonts"]))) or "none")
    for key in ("errors", "missing", "issues"):
        if rep[key]:
            print(key.upper() + ":")
            for line in rep[key]:
                print("  ", line)
    for line in [l for l in logs if "ERR_FAILED" not in l and "net::" not in l][:10]:
        print("LOG:", line)


if __name__ == "__main__":
    main()
