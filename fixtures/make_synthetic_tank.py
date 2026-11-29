"""Write synthetic-matched-tank.xlsx: a shareable tank workbook with known expected outputs.

The Remaining Life sheet follows the survey layout WallScope imports from the API 650-653 template.
The WallScope Design sheet holds the matching design record. All values are invented.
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


def survey_cells():
    cells = {"A1": "Remaining Life (synthetic example)", "A2": "Equipment ID", "B2": EQUIPMENT,
             "A9": "Earlier inspection year", "B9": PRIOR, "A10": "Latest inspection year", "B10": LATEST,
             "A13": "Course", "B13": "Saved minimum (mm)", "E13": "Nominal (mm)"}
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


def write(path):
    sheets = [("Remaining Life", survey_cells()), ("WallScope Design", design_cells())]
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
    target = Path(__file__).with_name("synthetic-matched-tank.xlsx")
    write(target)
    print(target)
