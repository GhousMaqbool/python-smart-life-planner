"""PDFReportGenerator: builds professional PDFs with reportlab.

Inherits ID generation, validation and summaries from ReportGenerator.
PDFs are only produced for CONFIRMED plans/budgets and never overwrite files.
"""
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models.destination import COST_DISCLAIMER
from services.report_generator import ReportGenerator
from utils.calculations import format_pkr
from utils.errors import PDFGenerationError, ReportError, SmartPlannerError

NAVY = colors.Color(0.09, 0.27, 0.45)
LIGHT = colors.Color(0.93, 0.96, 0.99)


class PDFReportGenerator(ReportGenerator):
    def __init__(self, reports_dir="reports", developer=None, data_manager=None):
        self.reports_dir = Path(reports_dir)
        self.developer = {"developer_name": "Not configured", "github_username": "Not configured",
                          "email": "Not configured"}
        self.developer.update({k: str(v) for k, v in (developer or {}).items() if v})
        self.data_manager = data_manager
        base = getSampleStyleSheet()
        self.styles = {
            "brand": ParagraphStyle("brand", parent=base["Title"], fontSize=24, textColor=NAVY, spaceAfter=2),
            "title": ParagraphStyle("title", parent=base["Heading1"], fontSize=17, alignment=TA_CENTER, spaceAfter=8),
            "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=13, textColor=NAVY, spaceBefore=12, spaceAfter=5, keepWithNext=1),
            "body": ParagraphStyle("body", parent=base["Normal"], fontSize=9.5, leading=13),
            "cell": ParagraphStyle("cell", parent=base["Normal"], fontSize=9, leading=11),
            "note": ParagraphStyle("note", parent=base["Italic"], fontSize=8, leading=10, textColor=colors.dimgray),
        }
        self.styles["brand"].alignment = TA_CENTER

    # ---- public API ----------------------------------------------------------
    def generate_trip_pdf(self, record, confirmed=None, report_id=None):
        """Create the Pakistan Trip Plan PDF; returns the file path."""
        if confirmed is None:
            confirmed = bool(isinstance(record, dict) and record.get("confirmed"))
        if not confirmed:
            raise PDFGenerationError("Please review and confirm the trip plan before generating a PDF.")
        self.validate_trip_record(record)
        report_id = report_id or self.new_report_id("TRIP")
        story = self._trip_story(record, report_id)
        t = record["trip"]
        return self._build(story, report_id, "trip", f"Trip plan: {t['destination']}",
                           f"Pakistan Trip Plan - {t['destination']}")

    def generate_budget_pdf(self, budget, confirmed=False, report_id=None):
        """Create the Monthly Financial Report PDF; returns the file path."""
        if not confirmed:
            raise PDFGenerationError("Please review and confirm the budget before generating a PDF.")
        try:
            summary = budget.summary()
            expenses = budget.expenses
        except AttributeError:
            raise PDFGenerationError("Invalid budget data supplied for the report.")
        report_id = report_id or self.new_report_id("BUDGET")
        story = self._budget_story(summary, expenses, report_id)
        return self._build(story, report_id, "budget", f"{summary['budget_type']} budget {summary['month']}",
                           f"Monthly Financial Report - {summary['month']}")

    # ---- building blocks -------------------------------------------------------
    def _p(self, text, style="cell"):
        return Paragraph(escape(str(text)), self.styles[style])

    def _table(self, rows, widths, header=True, right=(), bold_rows=()):
        right_style = ParagraphStyle("cell_right", parent=self.styles["cell"], alignment=TA_RIGHT)
        data = []
        for r, row in enumerate(rows):
            cells = []
            for c, cell in enumerate(row):
                if hasattr(cell, "wrap"):                      # already a Paragraph (header/bold label)
                    cells.append(cell)
                    continue
                text = escape(str(cell))
                if r in bold_rows:
                    text = f"<b>{text}</b>"
                cells.append(Paragraph(text, right_style if c in right else self.styles["cell"]))
            data.append(cells)
        table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                 ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                      ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
            for i in range(1, len(rows)):
                if i % 2 == 0:
                    style.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
        for row in bold_rows:
            style.append(("BACKGROUND", (0, row), (-1, row), LIGHT))
        table.setStyle(TableStyle(style))
        return table

    def _header_cells(self, labels):
        style = ParagraphStyle("hdr", parent=self.styles["cell"], textColor=colors.white, fontName="Helvetica-Bold")
        return [Paragraph(escape(l), style) for l in labels]

    def _bold_cell(self, text):
        return Paragraph(f"<b>{escape(str(text))}</b>", self.styles["cell"])

    def _heading(self, title, subtitle_rows):
        rule = HRFlowable(width="100%", thickness=1.2, color=NAVY, spaceBefore=2, spaceAfter=8)
        return [Paragraph("Smart Life Planner", self.styles["brand"]), rule,
                Paragraph(escape(title), self.styles["title"]),
                self._table(subtitle_rows, [4.5 * cm, 12.5 * cm], header=False)]

    # ---- trip ---------------------------------------------------------------------
    def _trip_story(self, record, report_id):
        t, c, f = record["trip"], record["costs"], record["feasibility"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        story = self._heading("Pakistan Trip Plan", [
            [self._bold_cell("Report ID"), report_id], [self._bold_cell("Generated on"), now]])
        story.append(self._p("Trip Details", "h2"))
        story.append(self._table([
            [self._bold_cell("Destination"), f"{t['destination']} ({record.get('region', '')})"],
            [self._bold_cell("Departure city"), t["departure_city"]],
            [self._bold_cell("Travellers"), t["travellers"]],
            [self._bold_cell("Days / Nights"), f"{t['days']} days / {t['nights']} nights"],
            [self._bold_cell("Travel category"), t["travel_category"]],
            [self._bold_cell("Transportation"), f"{c['transport_mode']} (preference: {t['transport_preference']})"],
            [self._bold_cell("Accommodation"), f"{c['accommodation_tier']} (preference: {t['accommodation_preference']}), "
                                               f"{c['rooms']} room(s)"]],
            [4.5 * cm, 12.5 * cm], header=False))
        story.append(self._p("Cost Breakdown", "h2"))
        rows = [self._header_cells(["Item", "Basis", "Amount"]),
                ["Transportation", f"{format_pkr(c['transport_per_person'])} x {t['travellers']} travellers", format_pkr(c["transportation"])],
                ["Accommodation", f"{format_pkr(c['room_cost_per_night'])} x {c['rooms']} room(s) x {t['nights']} night(s)", format_pkr(c["accommodation"])],
                ["Food", f"{format_pkr(c['food_per_person_day'])} x {t['travellers']} x {t['days']} day(s)", format_pkr(c["food"])],
                ["Activities", "Per person per day", format_pkr(c["activities"])],
                ["Miscellaneous", "Per person per day", format_pkr(c["miscellaneous"])],
                ["Subtotal", "", format_pkr(c["subtotal"])],
                ["Emergency allowance", f"{c['emergency_percent']}% of subtotal", format_pkr(c["emergency_allowance"])],
                ["TOTAL ESTIMATED COST", "", format_pkr(c["total"])]]
        story.append(self._table(rows, [5 * cm, 8 * cm, 4 * cm], right=(2,), bold_rows=(6, 8)))
        story.append(self._p("Budget Summary", "h2"))
        balance_label, balance = ("Shortage", f["shortage"]) if f.get("shortage") else ("Remaining balance", f.get("remaining", 0))
        story.append(self._table([
            [self._bold_cell("Total estimated cost"), format_pkr(c["total"])],
            [self._bold_cell("Cost per person"), format_pkr(c["cost_per_person"])],
            [self._bold_cell("Available budget"), format_pkr(t["budget"])],
            [self._bold_cell(balance_label), format_pkr(balance)],
            [self._bold_cell("Final feasibility status"), f["status"]]],
            [8 * cm, 9 * cm], header=False, right=(1,)))
        story.append(Spacer(1, 6))
        story.append(self._p(record.get("disclaimer") or COST_DISCLAIMER, "note"))
        story.append(self._p("Day-wise Itinerary", "h2"))
        for day in record["itinerary"]:
            block = [self._p(f"Day {day['day']} - {day['title']}", "body")]
            block[0] = Paragraph(f"<b>Day {day['day']} - {escape(day['title'])}</b>", self.styles["body"])
            block += [Paragraph("&bull; " + escape(d), self.styles["body"]) for d in day["details"]]
            block.append(Spacer(1, 5))
            story.append(KeepTogether(block))
        return story

    # ---- budget -------------------------------------------------------------------
    def _budget_story(self, s, expenses, report_id):
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        story = self._heading("Monthly Financial Report", [
            [self._bold_cell("Budget month"), s["month"]], [self._bold_cell("Report date"), now],
            [self._bold_cell("Report ID"), report_id], [self._bold_cell("Budget type"), s["budget_type"]],
            [self._bold_cell("Total available amount"), format_pkr(s["total_amount"])]])
        story.append(self._p("Category-wise Planned vs Actual", "h2"))
        rows = [self._header_cells(["Category", "Planned", "Actual", "Difference", "Status"])]
        rows += [[r["category"], format_pkr(r["planned"]), format_pkr(r["actual"]), format_pkr(r["difference"]), r["status"]]
                 for r in s["rows"]]
        rows.append(["TOTAL", format_pkr(s["total_planned"]), format_pkr(s["total_actual"]),
                     format_pkr(s["total_planned"] - s["total_actual"]), ""])
        story.append(self._table(rows, [4.6 * cm, 3.1 * cm, 3.1 * cm, 3.4 * cm, 2.8 * cm], right=(1, 2, 3),
                                 bold_rows=(len(rows) - 1,)))
        story.append(self._p("Financial Summary", "h2"))
        story.append(self._table([
            [self._bold_cell("Total planned expenses"), format_pkr(s["total_planned"])],
            [self._bold_cell("Total actual expenses"), format_pkr(s["total_actual"])],
            [self._bold_cell("Remaining balance"), format_pkr(s["remaining_balance"])],
            [self._bold_cell("Savings"), format_pkr(s["savings"])],
            [self._bold_cell("Savings percentage"), f"{s['savings_percentage']}%"],
            [self._bold_cell("Unallocated amount"), format_pkr(s["unallocated"])],
            [self._bold_cell("Over-allocated (planned > available)"), format_pkr(s["over_allocated"])]],
            [9 * cm, 8 * cm], header=False, right=(1,)))
        story.append(self._p("Overspending", "h2"))
        if s["overspent_categories"]:
            over = [self._header_cells(["Category", "Over by"])] + \
                   [[c, format_pkr(a)] for c, a in s["overspent_categories"].items()]
            story.append(self._table(over, [9 * cm, 8 * cm], right=(1,)))
        else:
            story.append(self._p("No category exceeded its planned amount.", "body"))
        if s["is_overspent"]:
            story.append(Spacer(1, 4))
            story.append(self._p("Overall spending exceeds the total available amount.", "body"))
        story.append(self._p("Expense Records", "h2"))
        if expenses:
            rows = [self._header_cells(["ID", "Date", "Category", "Description", "Amount"])]
            rows += [[e.expense_id, e.date, e.category, e.description or "-", format_pkr(e.amount)] for e in expenses]
            story.append(self._table(rows, [1.8 * cm, 2.6 * cm, 4 * cm, 5.6 * cm, 3 * cm], right=(4,)))
        else:
            story.append(self._p("No expenses were recorded this month.", "body"))
        return story

    # ---- file output ----------------------------------------------------------------
    def _footer(self, canvas, doc):
        d = self.developer
        canvas.saveState()
        width, _ = A4
        canvas.setStrokeColor(NAVY)
        canvas.line(2 * cm, 1.9 * cm, width - 2 * cm, 1.9 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.dimgray)
        canvas.drawString(2 * cm, 1.45 * cm, f"Smart Life Planner | Developer: {d['developer_name']}")
        canvas.drawString(2 * cm, 1.05 * cm, f"GitHub: {d['github_username']} | Email: {d['email']}")
        canvas.drawRightString(width - 2 * cm, 1.45 * cm, f"Page {doc.page}")
        canvas.restoreState()

    def _unique_path(self, report_id):
        try:
            self.reports_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise PDFGenerationError(f"Cannot create reports folder: {exc}") from exc
        path, counter = self.reports_dir / f"{report_id}.pdf", 1
        while path.exists():
            path = self.reports_dir / f"{report_id}_{counter}.pdf"
            counter += 1
        return path

    def _build(self, story, report_id, kind, title, pdf_title):
        path = self._unique_path(report_id)
        try:
            doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                                    topMargin=1.8 * cm, bottomMargin=2.5 * cm, title=pdf_title,
                                    author=self.developer["developer_name"])
            doc.build(story, onFirstPage=self._footer, onLaterPages=self._footer)
        except Exception as exc:                      # reportlab/OS failures must never crash the app
            try:
                path.unlink()
            except OSError:
                pass
            raise PDFGenerationError(f"PDF generation failed: {exc}") from exc
        if self.data_manager is not None:
            try:
                self.data_manager.add_report({"report_id": report_id, "type": kind, "title": title,
                                              "path": str(path), "created": datetime.now().isoformat(timespec="seconds")})
            except SmartPlannerError:
                pass                                   # the PDF exists; only the index entry failed
        return path
