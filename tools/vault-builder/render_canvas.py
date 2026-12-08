"""Rough preview of a .canvas file as a PNG, to check the layout by eye."""
import json, sys, re
from PIL import Image, ImageDraw, ImageFont
PRESET = {"1": "#E5484D", "2": "#F76B15", "3": "#E0AC00", "4": "#46A758", "5": "#2E9BD6", "6": "#8E4EC6"}
def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        try: return ImageFont.truetype(p, size)
        except OSError: pass
    return ImageFont.load_default()
def main(path, out, scale):
    c = json.load(open(path))
    xs = [n["x"] for n in c["nodes"]] + [n["x"] + n["width"] for n in c["nodes"]]
    ys = [n["y"] for n in c["nodes"]] + [n["y"] + n["height"] for n in c["nodes"]]
    minx, miny, maxx, maxy = min(xs) - 40, min(ys) - 60, max(xs) + 40, max(ys) + 40
    W, H = int((maxx - minx) * scale), int((maxy - miny) * scale)
    img = Image.new("RGB", (W, H), "#1e1e1e"); d = ImageDraw.Draw(img)
    T = lambda x, y: ((x - minx) * scale, (y - miny) * scale)
    byid = {n["id"]: n for n in c["nodes"]}
    def anchor(n, side):
        x, y, w, h = n["x"], n["y"], n["width"], n["height"]
        return {"left": (x, y + h / 2), "right": (x + w, y + h / 2), "top": (x + w / 2, y), "bottom": (x + w / 2, y + h)}[side]
    for n in c["nodes"]:
        if n["type"] == "group":
            col = PRESET.get(n.get("color"), n.get("color", "#666666"))
            d.rectangle([T(n["x"], n["y"]), T(n["x"] + n["width"], n["y"] + n["height"])], outline=col, width=2)
            d.text(T(n["x"], n["y"] - 34), n.get("label", ""), fill=col, font=font(int(26 * scale)))
    for e in c["edges"]:
        a, b = byid[e["fromNode"]], byid[e["toNode"]]
        p, q = anchor(a, e.get("fromSide", "right")), anchor(b, e.get("toSide", "left"))
        d.line([T(*p), T(*q)], fill=PRESET.get(e.get("color"), e.get("color", "#999999")), width=2)
        if e.get("label"):
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            d.text(T(mx - 40, my - 10), e["label"], fill="#dddddd", font=font(int(18 * scale)))
    for n in c["nodes"]:
        if n["type"] == "group": continue
        col = PRESET.get(n.get("color"), n.get("color", "#888888"))
        d.rectangle([T(n["x"], n["y"]), T(n["x"] + n["width"], n["y"] + n["height"])], fill="#2a2a2a", outline=col, width=2)
        lines = n.get("text", "").split("\n")
        yy = n["y"] + 10
        for ln in lines:
            big = ln.startswith("#")
            t = re.sub(r"\[\[([^\]|]+)(\|[^\]]+)?\]\]", r"\1", ln.lstrip("# ").replace("**", ""))
            size = 26 if ln.startswith("# ") else (22 if big else 17)
            d.text(T(n["x"] + 12, yy), t[: int(n["width"] / (size * 0.52))], fill="#ffffff" if big else "#cfcfcf", font=font(int(size * scale)))
            yy += size + 10
    img.save(out); print(out, img.size)
main(sys.argv[1], sys.argv[2], float(sys.argv[3]))
