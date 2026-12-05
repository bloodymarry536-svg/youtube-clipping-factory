"""Build a static editorial preview from the verified speedrun brief."""
from html import escape


def _comparison_panel(graphics, axis_key, title):
    start, end = graphics[axis_key]
    rows = []
    for marker in graphics["markers"]:
        fraction = (marker["seconds"] - start) / (end - start)
        rows.append(
            '<div class="runner">'
            f'<span>{escape(marker["label"])}</span>'
            f'<strong>{escape(marker["clock"])}</strong></div>'
            f'<div class="track"><div class="bar" style="width:{fraction:.4%}"></div></div>'
        )
    return (
        f"<h3>{escape(title)}</h3>{''.join(rows)}"
        f'<p class="scale">{start:g}–{end:g} seconds</p>'
    )


def storyboard_html(briefs):
    cards = []
    for brief in briefs:
        graphics = brief["timing_graphics"]
        beats = []
        for beat in brief["beats"]:
            sources = " · ".join(
                f'<a href="{escape(url, quote=True)}">Source {index}</a>'
                for index, url in enumerate(beat["evidence"], 1)
            )
            beats.append(f'<li><p>{escape(beat["narration"])}</p><p>{escape(beat["visual"])}</p>{sources}</li>')
        cards.append(
            f'<article><h2>{escape(brief["title"])}</h2>'
            f'<div class="charts">{_comparison_panel(graphics, "overview_axis", "Full run times")}'
            f'{_comparison_panel(graphics, "detail_axis", graphics["detail_label"])}</div>'
            f'<h3>Narration and shots</h3><ol>{"".join(beats)}</ol></article>'
        )
    return """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GTA speedrun storyboard</title>
<style>
body { background:#101318; color:#f1f4f9; font:16px system-ui,sans-serif; max-width:48rem; margin:2rem auto; padding:0 1rem; }
article { margin:2rem 0; }
.charts { padding:1rem 1.5rem; background:#1c2430; border-radius:.75rem; }
.runner { display:flex; justify-content:space-between; gap:1rem; margin-top:.7rem; }
.track { background:#303b49; height:.5rem; border-radius:.25rem; overflow:hidden; }
.bar { background:#5ee5b5; height:100%; }
.scale { font-size:.85rem; color:#c0cad7; }
li { margin-bottom:1.3rem; }
a { color:#9ed6ff; }
</style>
<main><h1>GTA speedrun storyboard</h1><p>Editorial review required</p>""" + "".join(cards) + "</main></html>\n"
