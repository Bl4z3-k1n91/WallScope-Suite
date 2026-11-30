"""Write two shareable synthetic tank workbooks with known expected outputs. All values are invented.

synthetic-matched-tank.xlsx   Remaining Life survey plus a WallScope Design sheet (liquid level 5,000 mm).
synthetic-template-tank.xlsx  Remaining Life survey plus a design sheet in the API 650-653 template layout
                              ("API 653 - tmin 4.3.3.1 (a)"), with no liquid level, so fill to the top is assumed.
Run: python fixtures/make_synthetic_tank.py
"""

from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

EQUIPMENT = "Synthetic Tank ST-01"
PRIOR, LATEST = 2019, 2024
DIRECTIONS = ("North", "North-East", "East", "South-East", "South", "South-West", "West", "North-West")
NOMINAL = (10.0, 8.0, 6.0)
# Readings per course in compass order. None is a blank cell.
LATEST_READINGS = ((9.0, 9.4, 9.8, 3.0, 9.6, 9.9, 10.0, 9.5),
                   (7.6, 7.8, 7.9, 7.7, 7.5, 7.8, 7.9, 8.0),
                   (5.8, 5.9, 6.0, 5.7, 5.9, 6.0, 5.9, None))
EARLIER_READINGS = ((10.0, 9.9, 9.8, 4.0, 9.5, 10.0, 10.0, 9.7),
                    (0.0, 8.0, 7.9, 7.9, 7.8, 7.8, 8.0, 8.0),
                    (6.0, 6.0, 6.0, 5.9, 6.0, 6.0, 6.0, 6.0))
DESIGN = [("equipment_id", EQUIPMENT), ("diameter_m", 20.0), ("specific_gravity", 1.0),
          ("max_liquid_level_mm", 5000.0), (None, None),
          ("course", "height_mm", "yield_mpa", "tensile_mpa", "joint_efficiency", "corrosion_allowance_mm"),
          (1, 2500, 250, 400, 0.85, 1.5), (2, 2500, 250, 400, 0.85, 1.5), (3, 2500, 250, 400, 0.85, 1.5)]


TEMPLATE_NUMBER, TEMPLATE_NAME = "ST-02", "Synthetic Template Tank"
PSI_PER_MPA = 145.0377
# Hand-worked t_min for D = 20 m, G = 1, three 2,500 mm courses filled to 7,500 mm, Y 250, T 400, E 0.85 (verify.py).
TEMPLATE_T_MIN = (4.837515, 3.157823, 1.343470)


def survey_cells(template=False):
    cells = {"A1": "Remaining Life (synthetic example)"}
    if template:
        cells.update({"A4": "Equipment Number: ", "C4": TEMPLATE_NUMBER, "F4": "Equipment: ", "G4": TEMPLATE_NAME})
    else:
        cells.update({"A2": "Equipment ID", "B2": EQUIPMENT})
    cells.update({
             "A9": "Earlier inspection year", "B9": PRIOR, "A10": "Latest inspection year", "B10": LATEST,
             "A13": "Course", "B13": "Saved minimum (mm)", "E13": "Nominal (mm)"})
    for course in range(3):
        cells[f"A{14 + course}"] = course + 1
        cells[f"B{14 + course}"] = min(v for v in LATEST_READINGS[course] if v is not None)
        cells[f"E{14 + course}"] = NOMINAL[course]
    for start, year, readings in ((39, LATEST, LATEST_READINGS), (50, PRIOR, EARLIER_READINGS)):
        cells[f"A{start - 2}"] = year
        for course, (label, value) in enumerate(zip("ADF", "BEG")):
            cells[f"{label}{start - 1}"] = f"Strake Number: {course + 1}"
            for index, direction in enumerate(DIRECTIONS):
                cells[f"{label}{start + index}"] = direction
                reading = readings[course][index]
                if reading is not None:
                    cells[f"{value}{start + index}"] = reading
    return cells


def template_design_cells():
    """Values only, in the cells WallScope reads from the template's design sheet."""
    cells = {"A4": "Equipment Number: ", "C4": TEMPLATE_NUMBER, "F4": "Equipment: ", "H4": TEMPLATE_NAME,
             "A7": "Design", "G8": "Yield (MPa)", "I8": "Tensile (MPa)",
             "F9": "Course 1:", "G9": 250.0, "I9": 400.0, "F10": "Course 2, 3 & 4:", "G10": 250.0, "I10": 400.0,
             "A10": "Corrosion Allowance (in) & (mm):", "D10": 1.5 / 25.4, "E10": 1.5,
             "A11": "Nominal Diameter (ft) & (mm):", "E11": 20000.0,
             "A12": "Height (ft) & (mm):", "E12": 7500.0, "A13": "Specific Gravity:", "D13": 1.0,
             "A14": "Shell Course Height:", "B14": "(mm)", "C14": "(ft)",
             "A15": "Course 1:", "B15": 2500.0, "A16": "Course 2:", "B16": 2500.0, "A17": "Course 3: ", "B17": 2500.0,
             "A18": "Course 4:", "B18": 0.0,
             "A49": "Strake Number: 1", "D49": "Strake Number: 2", "A62": "Strake Number: 3", "D62": "Course number: 4"}
    for (y, t, e, tmin, saved), course in zip((("B54", "B55", "B56", "B58", "B79"), ("E54", "E55", "E56", "E58", "B81"),
                                               ("B67", "B68", "B69", "B71", "B83")), range(3)):
        # Like the template, t_min is the unfloored formula value and the saved limit adds the corrosion allowance.
        cells.update({y: 250 * PSI_PER_MPA, t: 400 * PSI_PER_MPA, e: 0.85, tmin: TEMPLATE_T_MIN[course],
                      saved: TEMPLATE_T_MIN[course] + 1.5})
    return cells


def design_cells():
    cells = {}
    for row, record in enumerate(DESIGN, 1):
        for column, value in zip("ABCDEF", record):
            if value is not None:
                cells[f"{column}{row}"] = value
    return cells


def sheet_xml(cells):
    def key(address):
        letters = "".join(c for c in address if c.isalpha())
        return int(address[len(letters):]), len(letters), letters
    rows = {}
    for address in sorted(cells, key=key):
        rows.setdefault(key(address)[0], []).append(address)
    body = []
    for row, addresses in sorted(rows.items()):
        parts = []
        for address in addresses:
            value = cells[address]
            if isinstance(value, str):
                parts.append(f'<c r="{address}" t="inlineStr"><is><t>{escape(value)}</t></is></c>')
            else:
                parts.append(f'<c r="{address}"><v>{value!r}</v></c>')
        body.append(f'<row r="{row}">{"".join(parts)}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(body)}</sheetData></worksheet>')


def write(path, sheets):
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                      for i in range(1, len(sheets) + 1)) + '</Types>')
        archive.writestr("_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml",
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            + "".join(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i, (name, _) in enumerate(sheets, 1))
            + '</sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>'
                      for i in range(1, len(sheets) + 1))
            + f'<Relationship Id="rId{len(sheets) + 1}" Type="{rel}/styles" Target="styles.xml"/></Relationships>')
        archive.writestr("xl/styles.xml",
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="{main}">'
            '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>')
        for i, (_, cells) in enumerate(sheets, 1):
            archive.writestr(f"xl/worksheets/sheet{i}.xml", sheet_xml(cells))


if __name__ == "__main__":
    here = Path(__file__).parent
    write(here / "synthetic-matched-tank.xlsx", [("Remaining Life", survey_cells()), ("WallScope Design", design_cells())])
    write(here / "synthetic-template-tank.xlsx",
          [("Remaining Life", survey_cells(template=True)), ("API 653 - tmin 4.3.3.1 (a)", template_design_cells())])
    print("Wrote synthetic-matched-tank.xlsx and synthetic-template-tank.xlsx")
