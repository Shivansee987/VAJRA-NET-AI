import textwrap

import pymupdf as fitz


def create_pdf_report(title: str, sections: list[tuple[str, list[str]]]) -> bytes:
    document = fitz.open()
    page = document.new_page()
    y = 52

    def add_line(value: str, *, size: int = 10, bold: bool = False) -> None:
        nonlocal page, y
        safe = value.encode("ascii", "replace").decode("ascii")
        for line in textwrap.wrap(safe, width=88, break_long_words=True, break_on_hyphens=False) or [""]:
            if y > 780:
                page = document.new_page()
                y = 52
            page.insert_text(
                (50, y),
                line,
                fontsize=size,
                fontname="hebo" if bold else "helv",
            )
            y += 14 if size <= 10 else 20

    add_line(title, size=16, bold=True)
    add_line("VAJRA-NET AI | informational report | not an official determination", size=8)
    y += 8
    for heading, lines in sections:
        add_line(heading, size=12, bold=True)
        for line in lines:
            add_line(line)
        y += 6
    for page_number, report_page in enumerate(document, start=1):
        report_page.insert_text(
            (50, 815),
            f"Page {page_number} | Verify source details independently.",
            fontsize=8,
            fontname="helv",
        )
    document.set_metadata({"title": title, "author": "VAJRA-NET AI", "subject": "Evidence-based analysis report"})
    contents = document.tobytes()
    document.close()
    return contents
