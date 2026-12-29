"""Rebuild the GitHub figure and a self-contained offline report."""
from html import escape
import json
from pathlib import Path
from analyze import analyze

ROOT = Path(__file__).resolve().parent


def summary(data):
    r = data["concentration"]["10"]
    return ("How much stock do the top ten sellers offer?",
            "Share of active listings with an identifiable seller",
            [(key, item["share"], f"{item['share']:.1%}", f"{item['top_listings']:,} of {item['identified_listings']:,}")
             for key, item in r.items()], "Each sample ranks its sellers independently. Unknown seller IDs are excluded.")


def figure(data):
    title, subtitle, bars, note = summary(data)
    height = 190 + len(bars) * 70
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="{height}" '
             f'viewBox="0 0 1040 {height}" font-family="Segoe UI,Arial,sans-serif" fill="#192d36" role="img">',
             f'<title>{escape(title)}</title><rect width="100%" height="100%" fill="#f9f8f3"/>',
             f'<path fill="#a53d2a" d="M0 0H1040V6H0Z"/>',
             f'<text x="37" y="58" font-family="Georgia,serif" font-size="32">{escape(title)}</text>',
             f'<text x="38" y="95" font-size="20" fill="#51616b">{escape(subtitle)}</text>']
    for i, (name, value, label, detail) in enumerate(bars):
        y = 154 + i * 70
        color = "#a53d2a" if i % 2 == 0 else "#496471"
        parts.extend([f'<text x="38" y="{y+7}" font-size="21">{escape(name)}</text>',
                      f'<rect x="270" y="{y-11}" width="415" height="22" rx="3" fill="#e2e6e5"/>',
                      f'<rect x="270" y="{y-11}" width="{415*value:.2f}" height="22" rx="3" fill="{color}"/>',
                      f'<text x="796" y="{y+8}" text-anchor="end" font-size="25" font-weight="600">{label}</text>',
                      f'<text x="997" y="{y+7}" text-anchor="end" font-size="19" fill="#51616b">{detail}</text>'])
    parts += [f'<text x="38" y="{height-27}" font-size="18" fill="#51616b">{escape(note)}</text>', '</svg>']
    return "\n".join(parts) + "\n"


def build(destination):
    data = analyze()
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "index.html").write_text(template.replace("@@DATA@@", payload), encoding="utf-8", newline="\n")
    (destination / "summary.svg").write_text(figure(data), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build(ROOT / "docs")
