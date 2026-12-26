"""Draw the illustrations of the DEMO site as SVG files (docs/enterprise/SOCIAL_DEMO.md).

    python -I scripts/generate_demo_assets.py

Original drawings made of simple shapes: no photo, no real person, no real brand,
no external file. Output: frontend/public/demo/ (committed; run again to redraw).
"""
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "demo"
# slug: (main colour, light colour, dark colour, emblem)
BRANDS = {
    "demo-busmaster": ("#1d4ed8", "#d6e4ff", "#0f1f4b", '<rect x="28" y="34" width="64" height="44" rx="9" fill="#fff"/><path d="M36 42h48v16H36z" fill="{c}"/><circle cx="43" cy="80" r="7" fill="#fff"/><circle cx="77" cy="80" r="7" fill="#fff"/>'),
    "demo-may-tra": ("#2f855a", "#c6f0d5", "#1c4532", '<path d="M60 88C28 74 32 40 60 26c28 14 32 48 0 62z" fill="#fff"/><path d="M60 88V42" stroke="{c}" stroke-width="4"/>'),
    "demo-sen-do": ("#c53060", "#fbd5e0", "#5c1230", '<g fill="#fff"><path d="M60 30c12 14 12 34 0 50-12-16-12-36 0-50z"/><path d="M30 46c18 2 28 16 30 34-18-2-30-16-30-34z" opacity=".8"/><path d="M90 46c-18 2-28 16-30 34 18-2 30-16 30-34z" opacity=".8"/></g>'),
    "demo-song-ngoc": ("#0e7490", "#bfeaf3", "#083344", '<g fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round"><path d="M26 50q11-14 23 0t23 0 22 0"/><path d="M26 72q11-14 23 0t23 0 22 0"/></g>'),
    "demo-lua-vang": ("#b7791f", "#fbe9bd", "#5f370e", '<g fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round"><path d="M34 34c30 6 22 46 52 52"/><path d="M50 28c30 8 20 40 42 46"/><path d="M28 52c26 6 22 32 42 38"/></g>'),
    "demo-canh-buom": ("#2563eb", "#cfdffc", "#172554", '<path d="M56 26v48H30z" fill="#fff"/><path d="M64 36v38h24z" fill="#fff" opacity=".8"/><path d="M28 80h64l-10 12H38z" fill="#fff"/>'),
    "demo-nui-cuc": ("#7c3aed", "#e2d6fb", "#2e1065", '<path d="M22 84l24-42 14 22 10-14 28 34z" fill="#fff"/><circle cx="82" cy="36" r="9" fill="#fde68a"/>'),
}
SKIN = ["#f6d3b8", "#eebf9b", "#dba27a"]
HAIR = ["#1f2937", "#3b2a20", "#4a3728", "#111827"]
WEAR = ["#2563eb", "#0e7490", "#b45309", "#be185d", "#15803d", "#6d28d9"]
BACK = ["#dbeafe", "#d1fae5", "#fef3c7", "#fce7f3", "#e0e7ff", "#ccfbf1"]


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img"><title>{title}</title>{body}</svg>\n')


def tag(x, y):  # every picture says what it is
    return (f'<g transform="translate({x} {y})"><rect width="74" height="24" rx="12" fill="#f59e0b"/>'
            '<text x="37" y="17" text-anchor="middle" font-family="system-ui,sans-serif" font-size="13" font-weight="700" fill="#451a03">DEMO</text></g>')


def avatar(i):
    skin, hair, wear, back = SKIN[i % 3], HAIR[i % 4], WEAR[i % 6], BACK[(i * 5 + 1) % 6]
    long_hair = i % 3 == 0
    b = f'<rect width="120" height="120" fill="{back}"/>'
    if long_hair:
        b += f'<path d="M32 56c0-40 56-40 56 0v34H32z" fill="{hair}"/>'
    b += f'<path d="M20 120c2-28 20-34 40-34s38 6 40 34z" fill="{wear}"/><rect x="51" y="72" width="18" height="20" rx="8" fill="{skin}"/>'
    b += f'<ellipse cx="60" cy="56" rx="21" ry="24" fill="{skin}"/>'
    b += (f'<path d="M37 54c-2-32 48-32 46 0-8-14-20-16-28-16-8 2-14 6-18 16z" fill="{hair}"/>' if i % 2 else
          f'<path d="M37 52c0-30 46-30 46 0-4-10-10-14-23-14s-19 4-23 14z" fill="{hair}"/>')
    b += '<g fill="#1f2937"><circle cx="52" cy="57" r="2.4"/><circle cx="68" cy="57" r="2.4"/></g><path d="M53 67q7 6 14 0" fill="none" stroke="#9a3412" stroke-width="2.4" stroke-linecap="round"/>'
    if i % 4 == 1:
        b += '<g fill="none" stroke="#334155" stroke-width="2"><circle cx="52" cy="57" r="7"/><circle cx="68" cy="57" r="7"/><path d="M59 57h2"/></g>'
    return svg(120, 120, b, "Hình vẽ minh họa, không phải người thật")


def bus(x, y, length, height, colour, dark, windows, wheels):
    """A coach seen from the side, front to the right."""
    top = height * .16
    b = f'<ellipse cx="{x + length / 2}" cy="{y + height + 22}" rx="{length * .52}" ry="9" fill="#0f172a" opacity=".16"/>'
    b += f'<path d="M{x + 14} {y}h{length - 60}q34 0 42 {height * .5}l4 {height * .3}v{height * .2}H{x}V{y + 14}q0-14 14-14z" fill="{colour}"/>'
    b += f'<path d="M{x} {y + height * .7}h{length}v{height * .3}H{x}z" fill="{dark}" opacity=".55"/>'
    usable = length - 84
    w = usable / windows
    for n in range(windows):
        b += f'<rect x="{x + 16 + n * w:.1f}" y="{y + top:.1f}" width="{w - 7:.1f}" height="{height * .36:.1f}" rx="5" fill="#e0f2fe"/>'
    b += f'<path d="M{x + length - 60} {y + top:.1f}h18q14 4 20 {height * .36:.1f}h-38z" fill="#bae6fd"/>'
    b += f'<rect x="{x + length - 8}" y="{y + height * .74:.1f}" width="10" height="9" rx="3" fill="#fde68a"/>'
    for f in wheels:
        b += f'<circle cx="{x + length * f:.1f}" cy="{y + height}" r="19" fill="#1e293b"/><circle cx="{x + length * f:.1f}" cy="{y + height}" r="8" fill="#cbd5e1"/>'
    return b


VEHICLES = {  # file: (label, length, height, colour, dark, windows, wheels)
    "limousine-9": ("Limousine 9 chỗ", 300, 112, "#334155", "#0f172a", 3, (.2, .78)),
    "16": ("Xe 16 chỗ", 340, 118, "#e2e8f0", "#64748b", 4, (.19, .79)),
    "29": ("Xe 29 chỗ", 420, 128, "#38bdf8", "#075985", 6, (.18, .8)),
    "45": ("Xe 45 chỗ", 520, 142, "#f8fafc", "#1d4ed8", 8, (.17, .27, .82)),
}


def scene(sky, hill, far):
    return (f'<rect width="800" height="300" fill="{sky}"/><circle cx="640" cy="70" r="30" fill="#fff" opacity=".85"/>'
            f'<path d="M0 210l120-90 90 60 130-100 150 120 110-70 200 110v60H0z" fill="{far}" opacity=".55"/>'
            f'<path d="M0 230q200-60 400-10t400-10v90H0z" fill="{hill}"/><rect y="262" width="800" height="38" fill="#475569"/>'
            '<path d="M0 281h800" stroke="#f8fafc" stroke-width="3" stroke-dasharray="28 22"/>')


def main():
    files = {f"avatars/{i + 1:02d}.svg": avatar(i) for i in range(12)}
    for slug, (c, light, dark, mark) in BRANDS.items():
        files[f"operators/{slug}-logo.svg"] = svg(120, 120, f'<rect width="120" height="120" fill="{c}"/>' + mark.replace("{c}", c), "Logo minh họa DEMO")
        files[f"operators/{slug}-cover.svg"] = svg(800, 300, scene(light, c, dark) + bus(250, 160, 300, 84, "#ffffff", c, 6, (.18, .8)) + tag(20, 18), "Ảnh bìa minh họa DEMO")
    for name, (label, length, height, colour, dark, windows, wheels) in VEHICLES.items():
        body = '<rect width="640" height="280" fill="#eef4fb"/><rect y="226" width="640" height="54" fill="#d5dfeb"/>'
        files[f"vehicles/{name}.svg"] = svg(640, 280, body + bus((640 - length) / 2, 226 - height, length, height, colour, dark, windows, wheels) + tag(20, 18), f"{label}, hình minh họa DEMO")
    files["journal/tips.svg"] = svg(800, 300, scene("#dbeafe", "#60a5fa", "#1e3a8a") + '<g transform="translate(320 110)"><rect width="160" height="120" rx="16" fill="#b45309"/><rect x="55" y="-22" width="50" height="26" rx="8" fill="none" stroke="#78350f" stroke-width="9"/><path d="M0 52h160" stroke="#78350f" stroke-width="7"/><rect x="66" y="42" width="28" height="22" rx="4" fill="#fde68a"/></g>' + tag(20, 18), "Minh họa DEMO: hành lý")
    files["journal/safety.svg"] = svg(800, 300, scene("#dcfce7", "#4ade80", "#14532d") + '<path d="M400 70l84 30v54c0 46-40 70-84 88-44-18-84-42-84-88v-54z" fill="#15803d"/><path d="M364 152l26 28 50-56" fill="none" stroke="#fff" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>' + tag(20, 18), "Minh họa DEMO: an toàn")
    files["journal/story.svg"] = svg(800, 300, scene("#ffedd5", "#fb923c", "#7c2d12") + bus(210, 146, 380, 98, "#fff7ed", "#c2410c", 7, (.18, .8)) + tag(20, 18), "Minh họa DEMO: chuyện trên đường")
    files["journal/news.svg"] = svg(800, 300, scene("#ede9fe", "#a78bfa", "#4c1d95") + '<g transform="translate(330 96)" fill="#6d28d9"><path d="M0 34h34l74-34v116l-74-34H0z"/><path d="M14 82h24l10 42H26z"/><path d="M122 38q18 20 0 40" fill="none" stroke="#6d28d9" stroke-width="9" stroke-linecap="round"/></g>' + tag(20, 18), "Minh họa DEMO: thông báo")
    # two more colourings of each article cover, so that a list does not repeat one picture
    tints = {"-2": (("#dbeafe", "#fef3c7"), ("#60a5fa", "#f59e0b"), ("#dcfce7", "#e0f2fe"), ("#4ade80", "#38bdf8"), ("#ffedd5", "#fce7f3"), ("#fb923c", "#f472b6"), ("#ede9fe", "#dcfce7"), ("#a78bfa", "#34d399")),
             "-3": (("#dbeafe", "#e0e7ff"), ("#60a5fa", "#818cf8"), ("#dcfce7", "#fef9c3"), ("#4ade80", "#a3e635"), ("#ffedd5", "#ccfbf1"), ("#fb923c", "#2dd4bf"), ("#ede9fe", "#ffe4e6"), ("#a78bfa", "#fb7185"))}
    for name in ("tips", "safety", "story", "news"):
        for suffix, swaps in tints.items():
            picture = files[f"journal/{name}.svg"]
            for old, new in swaps:
                picture = picture.replace(old, new)
            files[f"journal/{name}{suffix}.svg"] = picture
    for name, content in files.items():
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    print(f"{len(files)} files in {OUT}")


if __name__ == "__main__":
    main()
