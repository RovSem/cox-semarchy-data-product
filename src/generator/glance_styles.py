"""Record summary blocks ("At a glance") for a Semarchy data product form - part of the sdp-modernize skill.

A summary block is ONE MarkdownField whose value is a SemQL expression that builds inline-styled HTML at render
time (computed field: no stored attribute, no enricher, no length cap). This module builds that expression from
small fragments, and every fragment also carries a SAMPLE rendering, so the same definition produces:
  - `.semql`  -> the MarkdownField value   (apply.py inserts it; glance_field() wraps it for a generator config)
  - `.sample` -> a static HTML preview      (preview_page() writes a page to compare styles before deploying)

Three styles (each runtime-validated in a running SDP application, Design CLI 2.1):
  tiles(...)   KPI TILE STRIP - a row of tiles: small grey label over a large value, coloured left rule.
               Best on HUB records whose story is "how much hangs under me" (counts over child records).
  card(...)    PROFILE CARD  - a tinted rounded box: heading (who), subtitle (role / where), a detail line,
               then coloured status BADGES. Best on PERSON / PARTY records, where identity plus "can we reach
               them" (data-quality checks) matter most.
  banner(...)  STATUS BANNER - a band filled with the record's STATUS colour (status in capitals) over a row of
               boxed facts. Best on ASSET / PROCESS records whose story is one lifecycle status.

Rendering rules learned the hard way: only inline `style` is honoured (cellpadding,
bgcolor, border="1" are dropped); a MarkdownField in an EDITABLE step becomes a rich-text editor, so the field
needs authoringMode: force-browsing and belongs on the golden page only (hub_only); the HTML sits inside a SemQL
literal, so it must contain NO single quote; and every concatenated piece must be null-safe - in SQL one NULL
operand blanks the whole string, so wrap attributes in COALESCE and give every CASE an ELSE.

Height: a MarkdownField keeps a DEFAULT container height that is taller than any of these blocks, which leaves an
empty band between the summary and the next section. Each style therefore returns a Frag carrying `height` (pixels,
sized to its own markup) and both emitters - glance_field() here and the SdpGlance field in apply.py - write it as
componentProperties.contentHeight. Content taller than contentHeight is clipped, so size up, never down: tiles = 72
(runtime-validated), card = 116 / 140 with a detail line, banner = 180 (both estimated from the CSS - confirm on the
first deploy and correct here). A block whose badges or facts wrap to a second line needs a larger height: pass
height= to glance_field(), or "height" in the decisions draft.
"""
import html as _html

__all__ = ["Frag", "lit", "expr", "text", "cat", "case", "color_case", "colored", "yes_no", "pill",
           "check_pill", "count", "tiles", "tile", "card", "banner", "fact", "glance_field", "preview_page"]


# MarkdownField container heights in pixels (componentProperties.contentHeight) - see "Height" above.
TILES_HEIGHT, CARD_HEIGHT, CARD_DETAIL_HEIGHT, BANNER_HEIGHT = 72, 116, 140, 180


class Frag:
    """A piece of the summary: its SemQL (`semql`) and what it renders to on a sample record (`sample`)."""
    def __init__(self, semql, sample, height=None):
        self.semql, self.sample, self.height = semql, sample, height
    def __add__(self, other): return cat(self, other)
    def __repr__(self): return f"Frag({self.semql[:60]!r}...)"


def lit(markup):
    """Literal HTML. No single quote allowed: it would close the SemQL literal."""
    if "'" in markup:
        raise ValueError(f"single quote in summary HTML (breaks the SemQL literal): {markup[:80]}")
    return Frag("'" + markup + "'", markup)


def expr(semql, sample):
    """A SemQL expression that ALREADY returns a non-null string (escape-free sample text for the preview)."""
    return Frag(semql, _html.escape(str(sample)))


def text(attribute_expr, sample, default="Not set"):
    """An attribute (or text expression) made null-safe: COALESCE(<expr>, '<default>')."""
    return Frag(f"COALESCE({attribute_expr}, '{default}')", _html.escape(str(sample)))


def cat(*frags):
    """Concatenate fragments. Block heights add up (two blocks stacked), inline pieces carry none."""
    frags = [f for f in frags if f is not None]
    heights = [f.height for f in frags if f.height]
    return Frag(" || ".join(f.semql for f in frags), "".join(f.sample for f in frags),
                sum(heights) if heights else None)


def case(branches, else_frag, sample=0):
    """CASE WHEN <cond> THEN <frag> ... ELSE <frag> END. `sample` = index of the branch shown in the preview
    (len(branches) = the ELSE)."""
    sql = "CASE " + " ".join(f"WHEN {c} THEN {f.semql}" for c, f in branches) + f" ELSE {else_frag.semql} END"
    chosen = (branches + [(None, else_frag)])[sample][1]
    return Frag(sql, chosen.sample)


def color_case(attribute, colors, default="#546E7A", sample=None):
    """A colour chosen from an attribute's value: {value: '#RRGGBB'} -> COALESCE(CASE <attr> WHEN ... END, default)."""
    whens = " ".join(f"WHEN '{v}' THEN '{c}'" for v, c in colors.items())
    pick = colors.get(sample, default) if sample is not None else next(iter(colors.values()), default)
    return Frag(f"COALESCE(CASE {attribute} {whens} END, '{default}')", pick)


def colored(content, color):
    """`content` in a colour; `color` is a literal '#hex' or a colour Frag (color_case)."""
    if isinstance(color, str):
        return cat(lit(f'<span style="color:{color}">'), content, lit("</span>"))
    return cat(lit('<span style="color:'), color, lit('">'), content, lit("</span>"))


def _span(color, words): return lit(f'<span style="color:{color}">{words}</span>')


def yes_no(condition, yes="Yes", no="No", sample=True):
    """Green Yes / red No from a SemQL condition (a gap flag such as "known to CRM", "active", "verified")."""
    return case([(condition, _span("#2E7D32", yes))], _span("#C62828", no), sample=0 if sample else 1)


_PILL = "display:inline-block;border-radius:12px;padding:3px 12px;margin:0 8px 4px 0;font-size:12px;font-weight:600"


def pill(content, bg, fg="#FFFFFF", border=None):
    """A rounded badge. `content` is a Frag or plain words."""
    content = lit(content) if isinstance(content, str) else content
    edge = f";border:1px solid {border}" if border else ""
    return cat(lit(f'<span style="{_PILL};background:{bg};color:{fg}{edge}">'), content, lit("</span>"))


def check_pill(given, valid, what, sample="valid"):
    """Badge for a checked value: grey 'No <what>' / green '&#10003; <What> valid' / red '&#10007; <What> invalid'.
    `given` = the raw attribute, `valid` = the Boolean check result (compared through SEM_CAST_STRING: SemQL has
    no boolean literal)."""
    idx = {"none": 0, "valid": 1, "invalid": 2}[sample]
    return case([(f"{given} IS NULL", pill("No " + what.lower(), "#ECEFF1", "#607D8B", "#CFD8DC")),
                 (f"COALESCE(SEM_CAST_STRING({valid}), 'false') = 'true'", pill(f"&#10003; {what} valid", "#2E7D32"))],
                pill(f"&#10007; {what} invalid", "#C62828"), sample=idx)


def count(role, where=None, one=None, many=None, sample=3):
    """Number of related records over a TO-MANY role, as a string ('3', or '3 units' with one/many words)."""
    n = f"lookup count from {role}{' where ' + where if where else ''} end"
    sql = f"SEM_CAST_STRING({n})"
    smp = str(sample)
    if one and many:
        sql += f" || CASE WHEN {n} = 1 THEN ' {one}' ELSE ' {many}' END"
        smp += f" {one if sample == 1 else many}"
    return Frag(sql, smp)


# ---------------------------------------------------------------------------- style 1: KPI tile strip
def tile(label, value, accent):
    """One KPI tile: small grey label over a large value, coloured left rule."""
    return cat(lit(f'<td style="padding:6px 18px;border-left:4px solid {accent}">'
                   f'<div style="font-size:12px;color:#5F6B7A">{label}</div>'
                   f'<div style="font-size:22px;font-weight:600;color:#1F2A44">'), value, lit("</div></td>"))


def tiles(cells):
    """KPI TILE STRIP. cells = [(label, value Frag, accent '#hex'), ...] - 4 to 6 reads best."""
    f = cat(lit('<table style="border-collapse:collapse"><tr>'),
            *[tile(l, v, a) for l, v, a in cells], lit("</tr></table>"))
    f.height = TILES_HEIGHT
    return f


# ---------------------------------------------------------------------------- style 2: profile card
def card(heading, subtitle, detail, badges, accent="#00897B", tint="#E0F2F1", edge="#B2DFDB"):
    """PROFILE CARD. heading / subtitle / detail = Frags (detail may be None); badges = [pill Frags]."""
    parts = [lit(f'<div style="background:{tint};border:1px solid {edge};border-left:6px solid {accent};'
                 f'border-radius:10px;padding:14px 20px">'),
             lit('<div style="font-size:20px;font-weight:600;color:#1F2A44">'), heading,
             lit('</div><div style="font-size:14px;color:#37474F;margin-top:2px">'), subtitle]
    if detail is not None:
        parts += [lit('</div><div style="font-size:13px;color:#546E7A;margin:4px 0 10px 0">'), detail]
    parts += [lit("</div><div>"), *badges, lit("</div></div>")]
    f = cat(*parts)
    f.height = CARD_HEIGHT if detail is None else CARD_DETAIL_HEIGHT
    return f


# ---------------------------------------------------------------------------- style 3: status banner
def fact(label, value, accent):
    """One boxed fact under a banner."""
    return cat(lit(f'<td style="background:#FFFFFF;border:1px solid #DDE3EA;border-top:3px solid {accent};'
                   f'border-radius:6px;padding:8px 16px;min-width:140px">'
                   f'<div style="font-size:11px;color:#5F6B7A;letter-spacing:1px">{label.upper()}</div>'
                   f'<div style="font-size:16px;font-weight:600;color:#1F2A44">'), value, lit("</div></td>"))


def banner(caption, status, status_color, subtitle, facts):
    """STATUS BANNER. caption = small words over the status ('UNIT STATUS'); status = Frag (shown in capitals:
    wrap it as text('UPPER(Status)', ...)); status_color = color_case(...) Frag; subtitle = Frag;
    facts = [(label, value Frag, accent), ...] - 2 to 4."""
    f = cat(lit('<table style="border-collapse:collapse;width:100%"><tr><td style="background:'), status_color,
               lit(f';color:#FFFFFF;padding:14px 22px;border-radius:10px 10px 0 0">'
                   f'<div style="font-size:11px;letter-spacing:2px">{caption.upper()}</div>'
                   f'<div style="font-size:26px;font-weight:700">'), status,
               lit('</div><div style="font-size:13px;margin-top:2px">'), subtitle,
               lit('</div></td></tr><tr><td style="background:#F5F7FA;border:1px solid #E3E8EE;'
                   'border-radius:0 0 10px 10px;padding:12px 6px">'
                   '<table style="border-collapse:separate;border-spacing:8px 0"><tr>'),
               *[fact(l, v, a) for l, v, a in facts], lit("</tr></table></td></tr></table>"))
    f.height = BANNER_HEIGHT
    return f


# ---------------------------------------------------------------------------- wiring + preview
def glance_field(name, frag, label="At a glance", height=None):
    """For a project built with a GENERATOR (seml_engine-style config): the cfg["computed_fields"] entry for a summary block: golden page only (hub_only), rendered in browse mode
    (force-browsing), label hidden so the section title carries it. Put `name` alone in a first form_layout
    section, e.g. ("At a glance", [name]). The container is sized to the block (frag.height, or `height` to
    override) so no empty band is left below it."""
    fld = {"_name": name, "label": label, "value": frag.semql, "hub_only": True,
           "authoringMode": "force-browsing",
           "labelProperties": {"isVisible": "0", "isVisibleValueInterpreter": "LITERAL"}}
    h = height or frag.height
    if h:
        fld["componentProperties"] = {"contentHeight": str(h)}
    return fld


def preview_page(sections, title="At a glance - style preview"):
    """A standalone HTML page showing each (heading, Frag) on a sample record, to choose a style before deploying."""
    blocks = "".join(f'<section><h2>{_html.escape(h)}</h2><div class="slot">{f.sample}</div></section>'
                     for h, f in sections)
    return ("<!doctype html><html><head><meta charset=\"utf-8\"><title>" + _html.escape(title) + "</title>"
            "<style>body{font-family:Roboto,Segoe UI,Arial,sans-serif;background:#FAFAFA;margin:24px;color:#1F2A44}"
            "h1{font-size:20px}h2{font-size:14px;color:#5F6B7A;font-weight:600;margin:28px 0 8px}"
            ".slot{background:#FFFFFF;border:1px solid #E0E0E0;border-radius:4px;padding:16px;max-width:960px}"
            "</style></head><body><h1>" + _html.escape(title) + "</h1>"
            "<p>Sample values only. In the app each block is computed from the record.</p>" + blocks + "</body></html>")
