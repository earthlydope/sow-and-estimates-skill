"""Small writers for .xlsx and .docx using only the Python standard library.
Excel cells may hold formulas with cached values, so figures show even before Excel recalculates."""
import html, re, zipfile

ESC = lambda s: html.escape(str(s), quote=True)
BAD = re.compile(r"[^\t\n\r\x20-퟿-�]")
CLEAN = lambda s: ESC(BAD.sub("", str(s)))
ORANGE = "E26B0A"

# ---------------------------------------------------------------- Excel
# style ids
DEF, HDR, MONEY, DAYS, FLAG, BOLD, BMONEY, WRAP, PCT, TITLE, BDAYS = range(11)

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0;-#,##0"/><numFmt numFmtId="165" formatCode="#,##0.0"/></numFmts>
<fonts count="5">
<font><sz val="11"/><name val="Calibri"/><family val="2"/></font>
<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/><family val="2"/></font>
<font><sz val="11"/><color rgb="FFE26B0A"/><name val="Calibri"/><family val="2"/></font>
<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font>
<font><b/><sz val="14"/><name val="Calibri"/><family val="2"/></font>
</fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF1F3864"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="11">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment vertical="top"/></xf>
<xf numFmtId="164" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="10" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="165" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


class F:
    """A formula with its cached value (number, text or None)."""
    def __init__(self, formula, cached=None):
        self.f, self.v = formula, cached


def col(i):
    s = ""
    while True:
        i, r = divmod(i, 26)
        s = chr(65 + r) + s
        if i == 0:
            return s
        i -= 1


class Sheet:
    def __init__(self, name, widths=(), freeze=True):
        self.name, self.rows, self.widths, self.freeze = name, [], list(widths), freeze

    def add(self, cells=()):
        """cells: list of (value, style) or plain values. Returns the 1-based row number."""
        self.rows.append([c if isinstance(c, tuple) else (c, DEF) for c in cells])
        return len(self.rows)

    def header(self, titles):
        return self.add([(t, HDR) for t in titles])

    def xml(self):
        out = []
        for r, row in enumerate(self.rows, 1):
            cs = []
            for c, (v, st) in enumerate(row):
                ref = f"{col(c)}{r}"
                if isinstance(v, F):
                    cached = v.v
                    if isinstance(cached, bool):
                        cached = int(cached)
                    if isinstance(cached, (int, float)):
                        cs.append(f'<c r="{ref}" s="{st}"><f>{CLEAN(v.f)}</f><v>{cached}</v></c>')
                    else:
                        cs.append(f'<c r="{ref}" s="{st}" t="str"><f>{CLEAN(v.f)}</f><v>{CLEAN(cached or "")}</v></c>')
                elif v is None or v == "":
                    cs.append(f'<c r="{ref}" s="{st}"/>')
                elif isinstance(v, (int, float)) and not isinstance(v, bool):
                    cs.append(f'<c r="{ref}" s="{st}"><v>{v}</v></c>')
                else:
                    cs.append(f'<c r="{ref}" s="{st}" t="inlineStr"><is><t xml:space="preserve">{CLEAN(v)}</t></is></c>')
            out.append(f'<row r="{r}">{"".join(cs)}</row>')
        cols = "".join(f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>' for i, w in enumerate(self.widths))
        pane = ('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                if self.freeze else '<sheetViews><sheetView workbookViewId="0"/></sheetViews>')
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                + '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>' + pane + '<sheetFormatPr defaultRowHeight="15"/>' + (f"<cols>{cols}</cols>" if cols else "")
                + f'<sheetData>{"".join(out)}</sheetData><pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>'
                + '<pageSetup paperSize="9" orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>')


def write_xlsx(path, sheets):
    names = [s.name for s in sheets]
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          + "".join(f'<sheet name="{CLEAN(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1))
          + '</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
            + f'<Relationship Id="rId{len(sheets)+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1))
          + '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    root = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct); z.writestr("_rels/.rels", root)
        z.writestr("xl/workbook.xml", wb); z.writestr("xl/_rels/workbook.xml.rels", rels); z.writestr("xl/styles.xml", STYLES)
        for i, s in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", s.xml())


# ---------------------------------------------------------------- Word
class Run:
    def __init__(self, text, bold=False, color=None, italic=False):
        self.text, self.bold, self.color, self.italic = str(text), bold, color, italic


def todo(text):
    """A visibly unconfirmed item (orange)."""
    return Run(f"[To confirm: {text}]", color=ORANGE)


def _run(r):
    if not isinstance(r, Run):
        r = Run(r)
    pr = ""
    if r.bold: pr += "<w:b/>"
    if r.italic: pr += "<w:i/>"
    if r.color: pr += f'<w:color w:val="{r.color}"/>'
    parts = CLEAN(r.text).split("\n")
    t = '<w:br/>'.join(f'<w:t xml:space="preserve">{p}</w:t>' for p in parts)
    return f'<w:r>{"<w:rPr>"+pr+"</w:rPr>" if pr else ""}{t}</w:r>'


class Doc:
    def __init__(self):
        self.body = []

    def p(self, *runs, style=None, keep=False):
        ppr = ""
        if style: ppr += f'<w:pStyle w:val="{style}"/>'
        if keep: ppr += "<w:keepNext/>"
        self.body.append(f'<w:p>{"<w:pPr>"+ppr+"</w:pPr>" if ppr else ""}{"".join(_run(r) for r in runs)}</w:p>')

    def h1(self, text): self.p(text, style="Heading1")
    def h2(self, text): self.p(text, style="Heading2")
    def title(self, text): self.p(text, style="Title")

    def bullet(self, *runs):
        self.p(*runs, style="ListBullet")

    def pagebreak(self):
        self.body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def table(self, rows, widths, header=True, bold_last=False):
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        out = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>']
        for i, row in enumerate(rows):
            hd = header and i == 0
            out.append("<w:tr><w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if hd else "") + "</w:trPr>")
            keep = "<w:keepNext/>" if i < len(rows) - 1 and (hd or len(rows) <= 8) else ""
            for j, cell in enumerate(row):
                runs = cell if isinstance(cell, list) else [cell]
                runs = [r if isinstance(r, Run) else Run("" if r is None else r) for r in runs]
                if hd:
                    runs = [Run(r.text, bold=True, color=r.color or "FFFFFF") for r in runs]
                elif bold_last and i == len(rows) - 1:
                    runs = [Run(r.text, bold=True, color=r.color) for r in runs]
                shd = '<w:shd w:val="clear" w:color="auto" w:fill="1F3864"/>' if hd else ""
                out.append(f'<w:tc><w:tcPr><w:tcW w:w="{widths[j]}" w:type="dxa"/>{shd}</w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/>{keep}</w:pPr>{"".join(_run(r) for r in runs)}</w:p></w:tc>')
            out.append("</w:tr>")
        out.append("</w:tbl>")
        self.body.append("".join(out))
        self.p()

    def save(self, path, footer_text=""):
        W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>{"".join(self.body)}'
               '<w:sectPr><w:footerReference w:type="default" r:id="rId3"/><w:pgSz w:w="11906" w:h="16838"/>'
               '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')

        def style(sid, name, size, bold=False, color=None, before=0, after=120, outline=None, extra=""):
            rpr = ("<w:b/>" if bold else "") + (f'<w:color w:val="{color}"/>' if color else "") + f'<w:sz w:val="{size*2}"/><w:szCs w:val="{size*2}"/>'
            ol = f'<w:outlineLvl w:val="{outline}"/>' if outline is not None else ""
            kn = "<w:keepNext/>" if outline is not None else ""
            return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/><w:qFormat/>'
                    f'<w:pPr>{kn}{extra}<w:spacing w:before="{before}" w:after="{after}"/>{ol}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')

        styles = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {W}>'
                  '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri" w:eastAsia="Calibri"/>'
                  '<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-GB"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
                  '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
                  + style("Title", "Title", 20, True, "1F3864", 0, 200)
                  + style("Heading1", "heading 1", 14, True, "1F3864", 280, 120, 0)
                  + style("Heading2", "heading 2", 12, True, "2E5597", 160, 80, 1)
                  + style("TableText", "Table Text", 10, after=0)
                  + style("ListBullet", "List Bullet", 11, after=60, extra='<w:numPr><w:numId w:val="1"/></w:numPr>')
                  + '<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>'
                  + "".join(f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="A6A6A6"/>' for b in ("top", "left", "bottom", "right", "insideH", "insideV"))
                  + '</w:tblBorders><w:tblCellMar><w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style></w:styles>')
        numbering = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {W}><w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                     '<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
                     '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')
        footer = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {W}><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr>'
                  f'{_run(footer_text + "   Page ")}<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
                  '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
        ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
              '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
              '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
              '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
        root = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        drels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                 '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
                 '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/></Relationships>')
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", ct); z.writestr("_rels/.rels", root)
            z.writestr("word/document.xml", doc); z.writestr("word/styles.xml", styles); z.writestr("word/numbering.xml", numbering)
            z.writestr("word/footer1.xml", footer); z.writestr("word/_rels/document.xml.rels", drels)
