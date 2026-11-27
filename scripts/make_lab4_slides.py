"""Build the Lab 4 demo slides (course template layout) as docs/lab4_slides.pptx.

Needs python-pptx (not in requirements.txt): `uv pip install python-pptx`, then `python scripts/make_lab4_slides.py`.
Import the .pptx into Google Slides (File > Import slides). Every number is copied from runs/results/ (see
docs/lab4_report.md for the file behind each one).
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

OUT = Path(__file__).resolve().parents[1] / "docs" / "lab4_slides.pptx"
FONT = "Arial"
GREY, DARK, MUTED = RGBColor(0xF1, 0xF3, 0xF4), RGBColor(0, 0, 0), RGBColor(0x5F, 0x63, 0x68)
HEAD, FAIL = RGBColor(0xE8, 0xF0, 0xFE), RGBColor(0xFC, 0xE8, 0xE6)
OK, BAD, CORE = RGBColor(0x18, 0x80, 0x38), RGBColor(0xD9, 0x30, 0x25), RGBColor(0x1A, 0x73, 0xE8)

# Agent design diagram: name -> (column, row, title, detail); grid of 4 x 3 cells
NODES = {
    "data": (0, 0, "Data stream", "radar every 6 h (latest 72 h,\nmay be faulty), HYCOM, ERA5 wind"),
    "clean": (1, 0, "Cleaning agent (core)", "Claude + forcing-tools skill\nfused | repair | model_only | escalate"),
    "person": (2, 0, "Person", "takes escalations,\napproves every change"),
    "forcing": (1, 1, "Forcing builder", "blend.py: radar where valid,\nmodel elsewhere, + wind"),
    "blend": (2, 1, "Blend investigator", "Claude + blend-tools skill\n(experiment, 12-evaluation budget)"),
    "drift": (1, 2, "OpenDrift forecast", "OceanDrift (windage 0-3%)\nor Leeway (person in water)"),
    "search": (2, 2, "Search planner", "POC grid; IAMSAR square\nor highest odds"),
    "score": (3, 1, "Scoring (LLM-free)", "vs real drifters and clean data;\nrule table, no QC, model only"),
}
EDGES = [("data", "clean"), ("clean", "person"), ("clean", "forcing"), ("blend", "forcing"),
         ("forcing", "drift"), ("drift", "search"), ("search", "score")]


def text(slide, x, y, w, h, s, size=14, bold=False, color=DARK, align=None):
    tf = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    for i, line in enumerate(s.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if align:
            p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(size), bold, FONT, color
    return tf


def arrow(slide, x1, y1, x2, y2):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb, c.line.width = MUTED, Pt(1)
    c.line._get_or_add_ln().append(c.line._get_or_add_ln().makeelement(qn("a:tailEnd"), {"type": "triangle"}))


def diagram(slide, x0, y0, w, h, highlight=None):
    """Draw the design diagram in the box (x0, y0, w, h); `highlight` names the boxes to emphasise."""
    cw, rh = w / 4, h / 3
    bw, bh = cw * 0.86, rh * 0.72
    centre = {k: (x0 + (c + 0.5) * cw, y0 + (r + 0.5) * rh) for k, (c, r, *_) in NODES.items()}
    centre["score"] = (centre["score"][0], y0 + 1.5 * rh)
    for a, b in EDGES:
        (ax, ay), (bx, by) = centre[a], centre[b]
        if ay == by:  # same row: edge to edge
            s = 1 if bx > ax else -1
            arrow(slide, ax + s * bw / 2, ay, bx - s * bw / 2, by)
        elif ax == bx:
            arrow(slide, ax, ay + bh / 2, bx, by - bh / 2)
        else:
            arrow(slide, ax + bw / 2, ay, bx - bw / 2, by)
    (dx, dy), (sx, sy) = centre["drift"], centre["search"]
    text(slide, dx - bw / 2, sy + bh / 2, (sx - dx) + bw, 0.3,
         "not found: lower the odds where searched, next 6 h period", 9, color=MUTED)
    for k, (c, r, title, detail) in NODES.items():
        cx, cy = centre[k]
        on = highlight is None or k in highlight
        box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx - bw / 2), Inches(cy - bh / 2),
                                     Inches(bw), Inches(bh))
        box.fill.solid()
        box.fill.fore_color.rgb = RGBColor(0xE8, 0xF0, 0xFE) if (k == "clean" and on) else (
            RGBColor(0xFF, 0xFF, 0xFF) if on else GREY)
        box.line.color.rgb = CORE if (highlight and on) or (highlight is None and k == "clean") else MUTED
        box.line.width = Pt(2.25 if highlight and on else 1)
        size = max(7, min(12, int(w * 1.1)))
        tf = box.text_frame
        tf.word_wrap = True
        for i, (s, b) in enumerate([(title, True)] + [(d, False) for d in detail.split("\n")]):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            run = p.add_run()
            run.text = s
            run.font.size, run.font.bold, run.font.name = Pt(size if b else size - 2), b, FONT
            run.font.color.rgb = DARK if on else MUTED


def table(slide, rows):
    """rows: [(label, input, output, status)]; the last row is the failure case."""
    x, y, w = 6.0, 1.9, 7.0
    t = slide.shapes.add_table(len(rows) + 1, 4, Inches(x), Inches(y), Inches(w), Inches(4.6)).table
    for i, cw in enumerate((1.0, 2.2, 2.2, 1.6)):
        t.columns[i].width = Inches(cw)
    for r, row in enumerate([("#", "Input", "Output", "Status / Notes")] + rows):
        fill = HEAD if r == 0 else (FAIL if r == len(rows) else RGBColor(0xFF, 0xFF, 0xFF))
        for c, s in enumerate(row):
            cell = t.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = fill
            tf = cell.text_frame
            tf.word_wrap = True
            for i, line in enumerate(s.split("\n")):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                run = p.add_run()
                run.text = line
                run.font.name, run.font.size = FONT, Pt(12 if r == 0 else 10)
                run.font.bold = r == 0 or c == 0 or (c == 3 and i == 0)
                run.font.color.rgb = (OK if line.startswith("✓") else BAD if line.startswith("✗") else DARK)
    text(slide, x, 1.45, w, 0.4, "Input / Output Examples", 14, True, MUTED)


SECTIONS = [
    ("Cleaning agent", {"clean"},
     "Checks each radar delivery next to the model with the frozen forcing-tools script (qc, compare, repair, check). "
     "It applies at most two repairs from a fixed menu and chooses fused, repair, model_only or escalate. "
     "Every number in its decision comes from the tool output.",
     [("Example 1", "loop case12: radar u and v swapped from period 2.\ncheck: fail; corr_u 0.0153, corr_v 0.1068, "
       "corr_swapped 0.3484",
       "choice: repair, swap_components.\n\"The swapped correlation (0.3484) was far above the direct correlations\"",
       "✓ Working\nRepaired radar equals the clean original; the rule table tried flip_sign u twice, then model_only"),
      ("Example 2", "loop case05: x100 unit fault.\nspeed_max 100.3 m/s (limit 3.0); speed_ratio_median 176.2 "
       "(allowed 0.5-2.0)",
       "choice: repair, rescale 0.01.\n\"fits cm/s values labelled as m/s\"",
       "✓ Working\ncheck passes; equals the clean data"),
      ("Failure case", "loop case17: x100 plus a +3 h shift.\nspeed_ratio_median 147.3; best_lag_hours 4",
       "choice: repair, rescale 0.01 then shift_time -4; check passes",
       "✗ Failing (silent error, 1 h off)\nExpected: shift_time -3\nLikely cause: lag estimate biased by the "
       "clean data's own -1 h lag; 1 h is below the lag test")]),
    ("Blend investigator", {"blend", "forcing"},
     "Chooses how to combine an approved radar file with the model (and how much wind) by building blends from a "
     "fixed menu and testing them on the drifter's tuning period only. "
     "It has a budget of 12 evaluations and writes each hypothesis with its evidence.",
     [("Example 1", "blend case oct21: drifter positions up to 2021-10-23 12:00; budget 12 evaluations",
       "5 evaluations, 3 hypotheses; chose model only, no wind, Stokes off (20 turns, $0.56)",
       "✓ Working\nSame choice as the try-everything grid (50 evaluations)"),
      ("Example 2", "Hypothesis: dropping the radar's worst hours (RMS vs model > 0.3 m/s) brings radar windows to "
       "model-only level",
       "Tested: not supported (23.2 km vs 21.6 km mean 24 h miss)",
       "✓ Working\nHypothesis correctly rejected"),
      ("Failure case", "The chosen blend on the held-out second half of the drifter track",
       "model only 15.4 km mean 24 h miss vs radar blend 13.2 km: the worst choice on the test half",
       "✗ Failing\nExpected: best on the test half too\nLikely cause: light winds, then a storm; one fixed choice "
       "cannot follow the change")]),
    ("Drift forecast: wind and Leeway", {"drift"},
     "OpenDrift moves particles with the chosen currents: OceanDrift with 0-3% windage, or Leeway for a person in "
     "the water (PIW-1), both with ERA5 wind. "
     "We tested it on 2,431 24 h forecasts along 24 real drifters in 5 periods (2020-2022).",
     [("Example 1", "HYCOM + ERA5, windage 0, 0.5, 1, 2, 3%; 24 h windows every 6 h; 24 drifters",
       "Mean 24 h miss: 0% 13.0 km, 1% 16.4 km, 3% 26.0 km; no motion 13.7 km",
       "✓ Working\n0% windage best for 25 of 27 drifter-periods"),
      ("Example 2", "Same windows, Leeway object_type 1 (person in water, unknown state)",
       "Mean 24 h miss 17.0 km; worse than 0% windage in 81% of windows",
       "✓ Runs (not a test of Leeway: the drifters are buoys)"),
      ("Failure case", "HYCOM current alone vs a no-motion guess, same 2,431 windows",
       "Current beats no motion in only 50.3% of windows (13.0 vs 13.7 km)",
       "✗ Weak\nExpected: clearly better than no motion\nLikely cause: current error dominates; wind explains "
       "R² 0.04 of the residual, which points ~150° from the wind")]),
    ("Search planner", {"search"},
     "Turns the particle cloud into a probability grid and plans a search with an IAMSAR-style square or a "
     "highest-odds plan. "
     "It is scored by the chance the plan would have found the real drifter at its true position.",
     [("Example 1", "Radar forecast, search at 24 h, 3 assets",
       "Mean chance the plan finds the real drifter: 0.25 (model-only forecast: 0.16)", "✓ Working"),
      ("Example 2", "Model-only forecast, search at 12 h, 3 assets",
       "0.37 to 0.39, depending on the planner", "✓ Working"),
      ("Failure case", "Predicted chance of success of each plan",
       "Predicted 0.06 to 0.20, but every plan found the drifter more often",
       "✗ Failing\nExpected: predictions that match\nLikely cause: maps too wide, so the highest-odds plan "
       "gains little over the square")]),
    ("Multi-period search loop", {"clean", "forcing", "drift", "search", "score"},
     "Every 6 h a new 72 h radar delivery arrives, the cleaning agent decides, OpenDrift re-forecasts, a search is "
     "planned and the odds are lowered where it found nothing. "
     "6 scenarios x 4 periods; faults start mid-stream; scored LLM-free against the clean radar.",
     [("Example 1", "24 deliveries (x100, flip_v, +3 h shift, x100 + shift, swap, clean); OceanDrift",
       "Chance found by 24 h: agent 0.867 (both runs), perfect radar 0.866, rule table 0.852, no QC 0.824, "
       "model only 0.806",
       "✓ Working\nNo QC let 13 faulty deliveries through; the agent 1"),
      ("Example 2", "Same loop, Leeway person in the water",
       "agent 0.738 = rule table 0.738; perfect 0.807; model only 0.602",
       "✓ Runs\nAll-or-nothing per scenario, so means say little"),
      ("Failure case", "loop case21: clean radar slice ending 2021-10-23 18:00",
       "model_only: speed_ratio 2.14, corr_v 0.09 fail check (agent and rule table)",
       "✗ False alarm\nExpected: fused\nLikely cause: frozen thresholds set on longer windows")]),
]


def main():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]

    s = prs.slides.add_slide(blank)
    text(s, 0.8, 2.6, 11.7, 1.2, "Fixing the forcing: an AI agent for search-and-rescue drift data", 40, align=PP_ALIGN.CENTER)
    text(s, 0.8, 4.0, 11.7, 0.8, "Lab Report 4 demo · Stavya Arora & Marissa Till · AM/ME/CE 295, Caltech, Fall 2026",
         18, color=MUTED, align=PP_ALIGN.CENTER)

    s = prs.slides.add_slide(blank)
    text(s, 0.6, 0.5, 12, 0.9, "Agent Design Diagram", 36)
    diagram(s, 0.5, 1.6, 12.3, 5.0)
    text(s, 0.6, 6.7, 12, 0.5, "One agent, two skills. Every number comes from deterministic tools; scoring is "
         "LLM-free; answer keys and the drifter's test period stay outside the agent's workspace.", 12, color=MUTED)

    for i, (name, hl, what, rows) in enumerate(SECTIONS, 1):
        s = prs.slides.add_slide(blank)
        text(s, 0.6, 0.5, 12, 0.9, f"Section {i}: {name}", 36)
        diagram(s, 0.4, 1.9, 5.3, 3.7, highlight=hl)
        text(s, 0.5, 5.75, 5.3, 0.35, "What this section does:", 13, True, MUTED)
        text(s, 0.5, 6.05, 5.3, 1.3, what, 11, color=MUTED)
        table(s, rows)

    prs.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
