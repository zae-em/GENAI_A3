"""Make the viewing PDF from the first-party rendered slides, preserving the editable PPTX."""
import argparse
from pathlib import Path

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    slides = sorted(args.input_dir.glob("slide-*.png"))
    if not slides:
        raise SystemExit("No rendered slides")
    width, height = 960, 540
    pdf = Canvas(str(args.output), pagesize=(width, height))
    pdf.setTitle("Anchor - Investor Pitch")
    pdf.setAuthor("Registered Anchor group; AI assistance declared")
    pdf.setSubject("Viewing snapshots of first-party renders. Editable native PPTX accompanies this PDF.")
    for slide in slides:
        pdf.drawImage(ImageReader(str(slide)), 0, 0, width=width, height=height)
        pdf.showPage()
    pdf.save()
    print(f"Exported {len(slides)} slide snapshots")


if __name__ == "__main__":
    main()
