import pytest
from pypdf import PdfReader

from models.budget import Budget
from pdf.pdf_generator import PDFReportGenerator
from services.report_generator import ReportGenerator
from utils.calculations import format_pkr
from utils.errors import PDFGenerationError, ReportError


@pytest.fixture
def generator(tmp_path, developer):
    return PDFReportGenerator(tmp_path / "reports", developer)


@pytest.fixture
def record(planner, trip_params):
    planner.create_plan(**trip_params)
    return planner.confirm_plan()


def pages(path):
    return [p.extract_text() for p in PdfReader(str(path)).pages]


def flat(path):
    return " ".join(" ".join(pages(path)).split())


# ---- confirmation rules -------------------------------------------------------
def test_trip_pdf_refused_before_confirmation(generator, planner, trip_params):
    planner.create_plan(**trip_params)
    unconfirmed = planner.build_record()                      # confirmed=False
    with pytest.raises(PDFGenerationError):
        generator.generate_trip_pdf(unconfirmed)
    assert not generator.reports_dir.exists() or not list(generator.reports_dir.glob("*.pdf"))


def test_budget_pdf_refused_before_confirmation(generator, budget):
    with pytest.raises(PDFGenerationError):
        generator.generate_budget_pdf(budget)
    with pytest.raises(PDFGenerationError):
        generator.generate_budget_pdf(budget, confirmed=False)


def test_pdf_created_after_confirmation(generator, record, budget):
    assert generator.generate_trip_pdf(record).exists()
    assert generator.generate_budget_pdf(budget, confirmed=True).exists()


# ---- content ----------------------------------------------------------------------
def test_trip_pdf_contents_match_application_calculations(generator, record, planner):
    text = flat(generator.generate_trip_pdf(record))
    c = record["costs"]
    for label in ("Smart Life Planner", "Pakistan Trip Plan", "Report ID", "Generated on", "Alpha", "Lahore",
                  "Day-wise Itinerary", "Day 1", "Day 3", record["feasibility"]["status"]):
        assert label in text
    for amount in (c["transportation"], c["accommodation"], c["food"], c["activities"], c["miscellaneous"],
                   c["emergency_allowance"], c["total"], record["trip"]["budget"], record["feasibility"]["remaining"]):
        assert format_pkr(amount) in text
    assert format_pkr(23320) in text and format_pkr(c["cost_per_person"]) in text
    assert c["total"] == planner.evaluate(planner.current_trip)["breakdown"].total


def test_over_budget_trip_pdf_shows_shortage(generator, planner, trip_params):
    planner.create_plan(**{**trip_params, "budget": 20000})
    text = flat(generator.generate_trip_pdf(planner.confirm_plan()))
    assert "Shortage" in text and format_pkr(3320) in text and "Over Budget" in text


def test_budget_pdf_contents_match_application_calculations(generator, budget):
    text = flat(generator.generate_budget_pdf(budget, confirmed=True))
    s = budget.summary()
    for label in ("Monthly Financial Report", "2025-03", "Home & Kitchen", "Report ID", "Electricity", "Overspent"):
        assert label in text
    for amount in (s["total_amount"], s["total_planned"], s["total_actual"], s["remaining_balance"], s["savings"], s["unallocated"]):
        assert format_pkr(amount) in text
    assert "53.0%" in text and format_pkr(2000) in text


def test_budget_pdf_with_no_expenses(generator):
    path = generator.generate_budget_pdf(Budget("2025-03", "Personal Finance", 5000), confirmed=True)
    text = flat(path)
    assert "No expenses were recorded" in text and "100.0%" in text


# ---- developer footer --------------------------------------------------------------------
def test_footer_contains_developer_details(generator, record, developer):
    text = flat(generator.generate_trip_pdf(record))
    assert developer["github_username"] in text and developer["email"] in text and developer["developer_name"] in text


def test_footer_and_page_numbers_on_every_page_of_multipage_trip(generator, planner, trip_params, developer):
    planner.create_plan(**{**trip_params, "days": 30, "nights": 29, "budget": 10_000_000})
    path = generator.generate_trip_pdf(planner.confirm_plan())
    texts = pages(path)
    assert len(texts) >= 2
    for number, text in enumerate(texts, 1):
        assert developer["github_username"] in text and developer["email"] in text
        assert f"Page {number}" in text


def test_footer_and_pagination_on_multipage_budget(generator, developer):
    b = Budget("2025-03", "Home & Kitchen", 1_000_000)
    for i in range(90):
        b.add_expense("Grocery", 100 + i, f"Purchase number {i}", "2025-03-05")
    texts = pages(generator.generate_budget_pdf(b, confirmed=True))
    assert len(texts) >= 2
    assert all(developer["github_username"] in t and developer["email"] in t for t in texts)
    assert "E090" in " ".join(texts)


def test_missing_developer_info_does_not_crash(tmp_path, record):
    path = PDFReportGenerator(tmp_path / "r", None).generate_trip_pdf(record)
    assert "Not configured" in flat(path)


# ---- files -----------------------------------------------------------------------------------
def test_missing_reports_directory_is_created(tmp_path, developer, record):
    target = tmp_path / "deep" / "reports"
    assert not target.exists()
    PDFReportGenerator(target, developer).generate_trip_pdf(record)
    assert target.is_dir()


def test_existing_reports_are_never_overwritten(generator, record):
    first = generator.generate_trip_pdf(record, report_id="FIXED-ID")
    marker = first.read_bytes()
    second = generator.generate_trip_pdf(record, report_id="FIXED-ID")
    third = generator.generate_trip_pdf(record, report_id="FIXED-ID")
    assert len({first, second, third}) == 3 and first.read_bytes() == marker
    assert second.name == "FIXED-ID_1.pdf"


def test_generated_report_ids_are_unique(generator):
    assert len({ReportGenerator.new_report_id("TRIP") for _ in range(200)}) == 200


def test_report_index_updated(tmp_path, developer, record, data_manager):
    gen = PDFReportGenerator(tmp_path / "r", developer, data_manager)
    path = gen.generate_trip_pdf(record)
    assert data_manager.load_reports()[0]["path"] == str(path)


def test_unwritable_reports_dir_raises_pdf_error(tmp_path, developer, record):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(PDFGenerationError):
        PDFReportGenerator(blocker / "reports", developer).generate_trip_pdf(record)


# ---- invalid data --------------------------------------------------------------------------------
@pytest.mark.parametrize("mutate", [
    lambda r: r.pop("costs"), lambda r: r["costs"].pop("total"), lambda r: r["costs"].update(total=1),
    lambda r: r["costs"].update(food=-5, subtotal=r["costs"]["subtotal"] - r["costs"]["food"] - 5),
    lambda r: r.update(itinerary=[]), lambda r: r["trip"].pop("destination"), lambda r: r["costs"].update(food="x"),
])
def test_invalid_trip_data_is_rejected(generator, record, mutate):
    mutate(record)
    with pytest.raises(ReportError):
        generator.generate_trip_pdf(record, confirmed=True)


@pytest.mark.parametrize("bad", [None, "text", {}, [], 42])
def test_invalid_report_inputs(generator, bad):
    with pytest.raises(ReportError):
        generator.generate_trip_pdf(bad, confirmed=True)
    with pytest.raises(PDFGenerationError):
        generator.generate_budget_pdf(bad, confirmed=True)


# ---- summaries (ReportGenerator) ----------------------------------------------------------------
def test_trip_summary_and_text(record):
    rg = ReportGenerator()
    s = rg.trip_summary(record)
    assert (s["total_cost"], s["budget"], s["remaining"], s["status"]) == (23320, 30000, 6680, "Within Budget")
    assert "PKR 23,320" in rg.trip_text(record) and "Remaining budget" in rg.trip_text(record)


def test_budget_summary_and_text(budget):
    rg = ReportGenerator()
    s = rg.budget_summary(budget)
    assert s["total_actual"] == 47000 and s["remaining_balance"] == 53000
    text = rg.budget_text(budget)
    assert "Electricity (+PKR 2,000)" in text and "Savings:         PKR 53,000 (53.0%)" in text


def test_budget_text_warnings():
    b = Budget("2025-03", "Home & Kitchen", 1000)
    b.set_planned("Rent", 5000)
    b.add_expense("Rent", 2000)
    text = ReportGenerator().budget_text(b)
    assert "planned amounts exceed" in text and "overall spending exceeds" in text
