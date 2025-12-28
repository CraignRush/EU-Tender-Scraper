"""Unit tests for Excel export module.

Tests cover Excel file creation, formatting, column handling,
hyperlinks, and data validation.
"""

import os
from pathlib import Path

import pytest
from openpyxl import load_workbook

from eu_vergabe_scraper.scraper.excel_exporter import ExcelExporter


# ==================== Tests for Basic Excel Creation ====================

@pytest.mark.unit
def test_erstelle_excel_export_basic(temp_dir, processed_tender):
    """Test basic Excel file creation.
    
    Verifies that a valid Excel file is created with the correct structure.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    ausschreibungen = [processed_tender]
    dateiname = "test_export.xlsx"
    
    filepath = exporter.erstelle_excel_export(ausschreibungen, dateiname)
    
    assert os.path.exists(filepath)
    assert filepath.endswith("test_export.xlsx")


@pytest.mark.unit
def test_erstelle_excel_export_empty_list(temp_dir):
    """Test Excel export with empty tender list.
    
    Verifies that ValueError is raised when no tenders provided.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    with pytest.raises(ValueError) as exc_info:
        exporter.erstelle_excel_export([], "test.xlsx")
    
    assert "no tenders" in str(exc_info.value).lower()


@pytest.mark.unit
def test_erstelle_excel_export_multiple_tenders(temp_dir, processed_tender):
    """Test Excel export with multiple tenders.
    
    Verifies that all tenders are written to the file.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    # Create multiple tenders
    ausschreibungen = []
    for i in range(5):
        tender = processed_tender.copy()
        tender["bekanntmachungsnummer"] = f"TEST-2025-{i:03d}"
        tender["nr"] = i + 1
        ausschreibungen.append(tender)
    
    filepath = exporter.erstelle_excel_export(ausschreibungen, "multi.xlsx")
    
    # Verify file contents
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Header + 5 data rows
    assert ws.max_row == 6


# ==================== Tests for Excel Formatting ====================

@pytest.mark.unit
def test_excel_header_formatting(temp_dir, processed_tender):
    """Test that header row has correct formatting.
    
    Verifies that headers are bold, centered, and have background color.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export([processed_tender], "headers.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Check first header cell
    header_cell = ws.cell(row=1, column=1)
    
    assert header_cell.font.bold is True
    # Accept various RGB formats (with/without alpha channel)
    rgb = header_cell.fill.start_color.rgb
    assert rgb in ["FF2E75B6", "2E75B6", "002E75B6"], f"Unexpected RGB: {rgb}"
    assert header_cell.alignment.horizontal == "center"


@pytest.mark.unit
def test_excel_color_coding_new(temp_dir, processed_tender):
    """Test that new tenders are highlighted in green.
    
    Verifies that _ist_neu=True results in green highlighting.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    processed_tender["_ist_neu"] = True
    
    filepath = exporter.erstelle_excel_export([processed_tender], "new.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Find bekanntmachungsnummer column (should be column 2)
    # Check data row (row 2)
    cell = ws.cell(row=2, column=2)
    
    # Green color for new (accept various formats)
    rgb = cell.fill.start_color.rgb
    assert rgb in ["FF92D050", "92D050", "0092D050"], f"Unexpected RGB: {rgb}"


@pytest.mark.unit
def test_excel_color_coding_known(temp_dir, processed_tender):
    """Test that known tenders are highlighted in gray.
    
    Verifies that _ist_neu=False results in gray highlighting.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    processed_tender["_ist_neu"] = False
    
    filepath = exporter.erstelle_excel_export([processed_tender], "known.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Check bekanntmachungsnummer cell
    cell = ws.cell(row=2, column=2)
    
    # Gray color for known (accept various formats)
    rgb = cell.fill.start_color.rgb
    assert rgb in ["FFD9D9D9", "D9D9D9", "00D9D9D9"], f"Unexpected RGB: {rgb}"


# ==================== Tests for Hyperlinks ====================

@pytest.mark.unit
def test_excel_hyperlinks(temp_dir, processed_tender):
    """Test that URL fields are converted to hyperlinks.
    
    Verifies that website, PDF, and submission URLs become clickable links.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export([processed_tender], "links.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Find website column (should have hyperlink)
    for col_idx in range(1, ws.max_column + 1):
        header = ws.cell(row=1, column=col_idx).value
        if header == "Website":
            cell = ws.cell(row=2, column=col_idx)
            assert cell.hyperlink is not None
            assert cell.value == "Link"
            break
    else:
        pytest.fail("Website column not found")


@pytest.mark.unit
def test_excel_number_formatting(temp_dir, processed_tender):
    """Test that numeric values have proper number formatting.
    
    Verifies that the 'wert' field is formatted as a number.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export([processed_tender], "numbers.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Find wert column
    for col_idx in range(1, ws.max_column + 1):
        header = ws.cell(row=1, column=col_idx).value
        if header == "Wert":
            cell = ws.cell(row=2, column=col_idx)
            assert cell.value == 100000.0
            assert cell.number_format == '#,##0.00'
            break


# ==================== Tests for Column Management ====================

@pytest.mark.unit
def test_excel_active_columns_only(temp_dir):
    """Test that only columns with data are included.
    
    Verifies that empty columns are filtered out.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    # Tender with sparse data
    sparse_tender = {
        "nr": 1,
        "bekanntmachungsnummer": "TEST-2025-001",
        "titel": "Test",
        "_ist_neu": True
    }
    
    filepath = exporter.erstelle_excel_export([sparse_tender], "sparse.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Should have fewer columns than full column set
    assert ws.max_column < 18  # Total columns defined


@pytest.mark.unit
def test_excel_auto_column_width(temp_dir, processed_tender):
    """Test that columns are auto-sized based on content.
    
    Verifies that column widths are adjusted appropriately.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export([processed_tender], "width.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Check that column widths are set
    for column_letter in ws.column_dimensions:
        width = ws.column_dimensions[column_letter].width
        assert width >= 8  # Minimum width
        assert width <= 80  # Maximum width


# ==================== Tests for Filters and Freezing ====================

@pytest.mark.unit
def test_excel_autofilter(temp_dir, processed_tender):
    """Test that autofilter is applied to header row.
    
    Verifies that Excel autofilter is enabled.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export([processed_tender], "filter.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Autofilter should be set
    assert ws.auto_filter.ref is not None


@pytest.mark.unit
def test_excel_freeze_panes(temp_dir, processed_tender):
    """Test that first row is frozen.
    
    Verifies that freeze panes is set to keep header visible.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export([processed_tender], "freeze.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Freeze should be at A2 (freeze first row)
    assert ws.freeze_panes == "A2"


# ==================== Tests for Expert Query Footer ====================

@pytest.mark.unit
def test_excel_expert_query_footer(temp_dir, processed_tender):
    """Test that expert query is added as footer.
    
    Verifies that TED Expert Search query is included in the file.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    expert_query = "classification-cpv IN (71320000) AND publication-date >= 20251127"
    
    filepath = exporter.erstelle_excel_export(
        [processed_tender],
        "query.xlsx",
        expert_query=expert_query
    )
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Find query row (should be 3 rows below data)
    query_row = 2 + 3  # Header + 1 data row + 2 empty rows
    cell = ws.cell(row=query_row, column=1)
    
    assert "TED Expert Search Query" in cell.value
    assert expert_query in cell.value


@pytest.mark.unit
def test_excel_no_expert_query(temp_dir, processed_tender):
    """Test Excel export without expert query.
    
    Verifies that file is created successfully without query footer.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    filepath = exporter.erstelle_excel_export(
        [processed_tender],
        "no_query.xlsx"
    )
    
    # Should succeed without errors
    assert os.path.exists(filepath)


# ==================== Tests for Data Validation ====================

@pytest.mark.unit
def test_validate_data_success(processed_tender):
    """Test data validation with valid data.
    
    Verifies that validation passes for complete data.
    """
    exporter = ExcelExporter()
    
    warnings = exporter.validate_data([processed_tender])
    
    assert len(warnings) == 0


@pytest.mark.unit
def test_validate_data_missing_required_field():
    """Test data validation with missing required field.
    
    Verifies that warnings are generated for missing required fields.
    """
    exporter = ExcelExporter()
    
    incomplete_tender = {
        "nr": 1,
        "bekanntmachungsnummer": "TEST-2025-001"
        # Missing "titel" which is required
    }
    
    warnings = exporter.validate_data([incomplete_tender])
    
    assert len(warnings) > 0
    assert any("titel" in w.lower() for w in warnings)


@pytest.mark.unit
def test_validate_data_empty_list():
    """Test data validation with empty list.
    
    Verifies that appropriate warning is generated.
    """
    exporter = ExcelExporter()
    
    warnings = exporter.validate_data([])
    
    assert len(warnings) == 1
    assert "no tenders" in warnings[0].lower()


@pytest.mark.unit
def test_validate_data_cell_length_limit():
    """Test data validation for Excel cell length limit.
    
    Verifies that warnings are generated for overly long text.
    """
    exporter = ExcelExporter()
    
    tender_with_long_text = {
        "nr": 1,
        "bekanntmachungsnummer": "TEST-2025-001",
        "titel": "Test",
        "zweck": "A" * 40000  # Exceeds Excel cell limit
    }
    
    warnings = exporter.validate_data([tender_with_long_text])
    
    assert len(warnings) > 0
    assert any("exceeds" in w.lower() for w in warnings)


# ==================== Tests for Custom Configuration ====================

@pytest.mark.unit
def test_exporter_custom_columns(temp_dir):
    """Test Excel exporter with custom column definitions.
    
    Verifies that custom columns are used instead of defaults.
    """
    custom_columns = [
        ("nr", "Number", False, False),
        ("titel", "Title", False, False)
    ]
    
    exporter = ExcelExporter(
        spalten_definitionen=custom_columns,
        ausgabe_verzeichnis=str(temp_dir)
    )
    
    tender = {
        "nr": 1,
        "titel": "Test",
        "_ist_neu": True
    }
    
    filepath = exporter.erstelle_excel_export([tender], "custom.xlsx")
    
    wb = load_workbook(filepath)
    ws = wb.active
    
    # Should only have 2 columns
    assert ws.max_column == 2
    assert ws.cell(row=1, column=1).value == "Number"
    assert ws.cell(row=1, column=2).value == "Title"


@pytest.mark.unit
def test_exporter_no_output_directory(processed_tender):
    """Test Excel exporter with no output directory.
    
    Verifies that files are created in current directory.
    """
    exporter = ExcelExporter()  # No output directory
    
    dateiname = "test_current_dir.xlsx"
    
    try:
        filepath = exporter.erstelle_excel_export([processed_tender], dateiname)
        
        assert os.path.exists(filepath)
        assert os.path.basename(filepath) == dateiname
    finally:
        # Cleanup
        if os.path.exists(dateiname):
            os.remove(dateiname)


# ==================== Integration Tests ====================

@pytest.mark.unit
def test_excel_complete_workflow(temp_dir, processed_tender):
    """Test complete Excel export workflow.
    
    Verifies end-to-end Excel generation with all features.
    """
    exporter = ExcelExporter(ausgabe_verzeichnis=str(temp_dir))
    
    # Create mix of new and known tenders
    tenders = []
    for i in range(10):
        tender = processed_tender.copy()
        tender["nr"] = i + 1
        tender["bekanntmachungsnummer"] = f"TEST-2025-{i:03d}"
        tender["_ist_neu"] = (i % 2 == 0)  # Alternate new/known
        tenders.append(tender)
    
    expert_query = "classification-cpv IN (71320000)"
    
    # Validate data
    warnings = exporter.validate_data(tenders)
    assert len(warnings) == 0
    
    # Create Excel
    filepath = exporter.erstelle_excel_export(
        tenders,
        "complete.xlsx",
        expert_query=expert_query
    )
    
    # Verify file
    assert os.path.exists(filepath)
    assert os.path.getsize(filepath) > 0
    
    # Verify contents
    wb = load_workbook(filepath)
    ws = wb.active
    
    assert ws.max_row == 11  # Header + 10 data rows
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref is not None
    
    # Check colors
    for row in range(2, 12):
        cell = ws.cell(row=row, column=2)
        # Should have either green or gray background
        assert cell.fill.start_color.rgb in ["FF92D050", "92D050", "FFD9D9D9", "D9D9D9"]
