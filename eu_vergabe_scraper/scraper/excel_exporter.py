"""Excel export functionality for TED tender notices.

This module provides Excel formatting and export capabilities for processed
tender notices, including styling, hyperlinks, filters, and metadata.
"""

import logging
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..common.constants import (
    EXCEL_CELL_FONT_SIZE,
    EXCEL_COLUMNS,
    EXCEL_HEADER_COLOR,
    EXCEL_HEADER_FONT_SIZE,
    EXCEL_HEADER_TEXT_COLOR,
    EXCEL_KNOWN_ROW_COLOR,
    EXCEL_LINK_COLOR,
    EXCEL_MAX_COLUMN_WIDTH,
    EXCEL_MIN_COLUMN_WIDTH,
    EXCEL_NEW_ROW_COLOR,
    EXCEL_NUMBER_FORMAT,
    EXCEL_QUERY_BG_COLOR,
    EXCEL_QUERY_FONT_SIZE,
    EXCEL_QUERY_TEXT_COLOR,
    REQUIRED_EXCEL_FIELDS,
)


logger = logging.getLogger(__name__)


class ExcelExporter:
    """Exporter for creating formatted Excel files from tender data.
    
    Handles Excel workbook creation with professional formatting including
    headers, colors, hyperlinks, filters, and automatic column sizing.
    
    Attributes:
        spalten_definitionen: List of column definitions (key, header, is_link, is_number).
        ausgabe_verzeichnis: Output directory for Excel files.
    """
    
    def __init__(
        self,
        spalten_definitionen: Optional[List[Tuple[str, str, bool, bool]]] = None,
        ausgabe_verzeichnis: str = ""
    ):
        """Initialize the Excel exporter.
        
        Args:
            spalten_definitionen: Optional list of column definitions.
                Each tuple: (key, header, is_link, is_number).
                If None, uses default from constants.
            ausgabe_verzeichnis: Optional output directory path.
                If empty, saves to current directory.
        """
        self.spalten_definitionen = spalten_definitionen or EXCEL_COLUMNS
        self.ausgabe_verzeichnis = ausgabe_verzeichnis
        
        logger.debug(
            f"ExcelExporter initialized: {len(self.spalten_definitionen)} columns, "
            f"output={ausgabe_verzeichnis or 'current dir'}"
        )
    
    def erstelle_excel_export(
        self,
        ausschreibungen: List[Dict],
        dateiname: Optional[str] = None,
        expert_query: Optional[str] = None
    ) -> str:
        """Export tender notices to a formatted Excel file.
        
        Creates an Excel workbook with:
        - Formatted header row with colors and filters
        - Data rows with color-coding for new/known tenders
        - Hyperlinks for URLs
        - Automatic column width adjustment
        - Frozen header row
        - Optional Expert Query footer
        
        Args:
            ausschreibungen: List of processed tender dictionaries.
            dateiname: Optional output filename (without path). 
                If None, generates filename using ISO week format:
                EU_Ausschreibungen_KW{week}_{year}.xlsx
            expert_query: Optional TED Expert Search query string to add as footer.
        
        Returns:
            Full path to the created Excel file.
            
        Raises:
            ValueError: If ausschreibungen is empty.
            OSError: If file cannot be written.
            
        Example:
            >>> exporter = ExcelExporter()
            >>> filepath = exporter.erstelle_excel_export(
            ...     tenders,
            ...     "tenders_2025-12-27.xlsx",
            ...     expert_query="classification-cpv IN (71322200)"
            ... )
            >>> print(f"Saved to {filepath}")
        """
        if not ausschreibungen:
            logger.warning("No tenders to export")
            raise ValueError("No tenders provided for export")
        
        # Generate filename using ISO calendar week if not provided
        if dateiname is None:
            iso_cal = datetime.now().isocalendar()
            kw_nummer = iso_cal[1]  # Week number
            jahr = iso_cal[0]  # Year
            dateiname = f"EU_Ausschreibungen_KW{kw_nummer:02d}_{jahr}.xlsx"
            logger.debug(f"Generated filename: {dateiname}")
        
        logger.info(f"Starting Excel export: {len(ausschreibungen)} entries")
        
        # Prepare data
        daten_liste = self._prepare_data(ausschreibungen)
        
        # Create workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Ausschreibungen"
        
        # Determine active columns (only those with data)
        aktive_spalten = self._filter_active_columns(daten_liste)
        logger.debug(
            f"Active columns: {len(aktive_spalten)} of "
            f"{len(self.spalten_definitionen)}"
        )
        
        # Write header
        self._write_header(ws, aktive_spalten)
        
        # Write data rows
        bekanntmachung_col = self._write_data_rows(ws, daten_liste, aktive_spalten)
        
        # Auto-fit column widths
        self._auto_fit_columns(ws)
        
        # Apply autofilter
        if daten_liste:
            ws.auto_filter.ref = (
                f"A1:{get_column_letter(len(aktive_spalten))}{len(daten_liste) + 1}"
            )
        
        # Freeze first row
        ws.freeze_panes = "A2"
        
        # Add Expert Query footer if provided
        if expert_query:
            self._add_expert_query_footer(
                ws, 
                expert_query, 
                len(daten_liste), 
                len(aktive_spalten)
            )
        
        # Save file
        dateipfad = self._save_workbook(wb, dateiname)
        
        return dateipfad
    
    def _prepare_data(self, ausschreibungen: List[Dict]) -> List[Dict]:
        """Prepare data for Excel export.
        
        Converts tender dictionaries to a format suitable for Excel export,
        adding row numbers and ensuring all required fields exist.
        
        Args:
            ausschreibungen: List of tender dictionaries.
        
        Returns:
            List of prepared data dictionaries.
        """
        daten_liste = []
        for idx, a in enumerate(ausschreibungen, 1):
            daten = {key: a.get(key, "") for key, _, _, _ in self.spalten_definitionen}
            daten["nr"] = idx
            daten["_ist_neu"] = a.get("_ist_neu", True)
            daten_liste.append(daten)
        return daten_liste
    
    def _filter_active_columns(self, daten_liste: List[Dict]) -> List[Tuple]:
        """Filter columns to only those with data.
        
        Determines which columns should be included in the export based on
        whether they contain any non-empty values, always including required fields.
        
        Args:
            daten_liste: List of prepared data dictionaries.
        
        Returns:
            List of active column definitions (key, header, is_link, is_number).
        """
        aktive_spalten = []
        for key, header, ist_link, ist_zahl in self.spalten_definitionen:
            # Column is active if it has at least one value or is required
            has_data = any(daten.get(key) for daten in daten_liste)
            is_required = key in REQUIRED_EXCEL_FIELDS
            
            if has_data or is_required:
                aktive_spalten.append((key, header, ist_link, ist_zahl))
        
        return aktive_spalten
    
    def _write_header(self, ws, aktive_spalten: List[Tuple]) -> None:
        """Write formatted header row.
        
        Creates the header row with styling: blue background, white bold text,
        centered alignment, and borders.
        
        Args:
            ws: Worksheet object.
            aktive_spalten: List of active column definitions.
        """
        header_font = Font(
            bold=True, 
            size=EXCEL_HEADER_FONT_SIZE, 
            color=EXCEL_HEADER_TEXT_COLOR
        )
        header_fill = PatternFill(
            start_color=EXCEL_HEADER_COLOR,
            end_color=EXCEL_HEADER_COLOR,
            fill_type="solid"
        )
        header_alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )
        thin_border = Border(
            left=Side(style='thin', color='000000'),
            right=Side(style='thin', color='000000'),
            top=Side(style='thin', color='000000'),
            bottom=Side(style='thin', color='000000')
        )
        
        for col_idx, (key, header, ist_link, ist_zahl) in enumerate(aktive_spalten, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border
    
    def _write_data_rows(
        self,
        ws,
        daten_liste: List[Dict],
        aktive_spalten: List[Tuple]
    ) -> Optional[int]:
        """Write data rows with formatting.
        
        Writes all data rows with appropriate formatting:
        - Color-coding for new/known tenders
        - Hyperlinks for URL fields
        - Number formatting for numeric fields
        - Text wrapping and borders
        
        Args:
            ws: Worksheet object.
            daten_liste: List of data dictionaries.
            aktive_spalten: List of active column definitions.
        
        Returns:
            Column index of "bekanntmachungsnummer" field, or None if not present.
        """
        cell_font = Font(size=EXCEL_CELL_FONT_SIZE)
        cell_alignment = Alignment(vertical="top", wrap_text=True)
        number_alignment = Alignment(vertical="top", horizontal="right")
        
        neu_fill = PatternFill(
            start_color=EXCEL_NEW_ROW_COLOR,
            end_color=EXCEL_NEW_ROW_COLOR,
            fill_type="solid"
        )
        bekannt_fill = PatternFill(
            start_color=EXCEL_KNOWN_ROW_COLOR,
            end_color=EXCEL_KNOWN_ROW_COLOR,
            fill_type="solid"
        )
        
        thin_border = Border(
            left=Side(style='thin', color='000000'),
            right=Side(style='thin', color='000000'),
            top=Side(style='thin', color='000000'),
            bottom=Side(style='thin', color='000000')
        )
        
        # Find bekanntmachungsnummer column for color highlighting
        bekanntmachung_col = next(
            (i for i, (k, h, l, z) in enumerate(aktive_spalten, 1) 
             if k == "bekanntmachungsnummer"),
            None
        )
        
        for row_idx, daten in enumerate(daten_liste, 2):
            ist_neu = daten.get("_ist_neu", True)
            
            for col_idx, (key, header, ist_link, ist_zahl) in enumerate(aktive_spalten, 1):
                wert = daten.get(key, "")
                
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.font = cell_font
                cell.border = thin_border
                
                # Color-code bekanntmachungsnummer column
                if col_idx == bekanntmachung_col:
                    cell.fill = neu_fill if ist_neu else bekannt_fill
                
                if ist_link and wert:
                    # Create hyperlink
                    cell.value = "Link"
                    cell.hyperlink = wert
                    cell.font = Font(
                        size=EXCEL_CELL_FONT_SIZE,
                        color=EXCEL_LINK_COLOR,
                        underline="single"
                    )
                    cell.alignment = Alignment(vertical="top", horizontal="center")
                elif ist_zahl and wert is not None:
                    # Format as number
                    cell.value = wert
                    cell.number_format = EXCEL_NUMBER_FORMAT
                    cell.alignment = number_alignment
                else:
                    # Regular text
                    cell.value = wert if wert else ""
                    cell.alignment = cell_alignment
        
        return bekanntmachung_col
    
    def _auto_fit_columns(self, ws) -> None:
        """Automatically adjust column widths based on content.
        
        Sets column widths to fit content with minimum and maximum constraints.
        
        Args:
            ws: Worksheet object.
        """
        for column in ws.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            
            for cell in column:
                try:
                    if cell.value:
                        cell_length = len(str(cell.value))
                        max_length = max(max_length, cell_length)
                except:
                    pass
            
            adjusted_width = min(
                max(max_length + 2, EXCEL_MIN_COLUMN_WIDTH),
                EXCEL_MAX_COLUMN_WIDTH
            )
            ws.column_dimensions[column_letter].width = adjusted_width
    
    def _add_expert_query_footer(
        self,
        ws,
        expert_query: str,
        data_row_count: int,
        column_count: int
    ) -> None:
        """Add TED Expert Query as footer below data.
        
        Adds the Expert Search query string in a merged cell below the data
        with gray background and italic text.
        
        Args:
            ws: Worksheet object.
            expert_query: TED Expert Search query string.
            data_row_count: Number of data rows (excluding header).
            column_count: Number of columns.
        """
        query_zeile = data_row_count + 3  # Leave 2 empty rows
        
        # Merge cells for query
        ws.merge_cells(
            start_row=query_zeile,
            start_column=1,
            end_row=query_zeile,
            end_column=column_count
        )
        
        query_cell = ws.cell(row=query_zeile, column=1)
        query_cell.value = f"TED Expert Search Query: {expert_query}"
        query_cell.font = Font(
            size=EXCEL_QUERY_FONT_SIZE,
            italic=True,
            color=EXCEL_QUERY_TEXT_COLOR
        )
        query_cell.alignment = Alignment(vertical="top", wrap_text=False)
        query_cell.fill = PatternFill(
            start_color=EXCEL_QUERY_BG_COLOR,
            end_color=EXCEL_QUERY_BG_COLOR,
            fill_type="solid"
        )
        query_cell.border = Border(
            left=Side(style='thin', color='000000'),
            right=Side(style='thin', color='000000'),
            top=Side(style='thin', color='000000'),
            bottom=Side(style='thin', color='000000')
        )
        
        logger.debug(f"Expert Query added in row {query_zeile}")
    
    def _save_workbook(self, wb: Workbook, dateiname: str) -> str:
        """Save workbook to file.
        
        Saves the Excel workbook to the configured output directory.
        
        Args:
            wb: Workbook object to save.
            dateiname: Filename (without path).
        
        Returns:
            Full path to the saved file.
            
        Raises:
            OSError: If file cannot be saved.
        """
        dateipfad = os.path.join(self.ausgabe_verzeichnis, dateiname) if self.ausgabe_verzeichnis else dateiname
        
        # Ensure output directory exists
        if self.ausgabe_verzeichnis and not os.path.exists(self.ausgabe_verzeichnis):
            os.makedirs(self.ausgabe_verzeichnis, exist_ok=True)
            logger.debug(f"Created output directory: {self.ausgabe_verzeichnis}")
        
        wb.save(dateipfad)
        
        file_size_kb = os.path.getsize(dateipfad) / 1024 if os.path.exists(dateipfad) else 0
        logger.info(f"✓ Excel saved: {dateipfad}")
        logger.info(
            f"  File size: {file_size_kb:.1f} KB, "
            f"{wb.active.max_row - 1} data rows, "
            f"{wb.active.max_column} columns"
        )
        
        return dateipfad
    
    def validate_data(self, ausschreibungen: List[Dict]) -> List[str]:
        """Validate tender data before export.
        
        Checks for common data quality issues that might affect Excel export.
        
        Args:
            ausschreibungen: List of tender dictionaries to validate.
        
        Returns:
            List of validation warning messages (empty if no issues).
            
        Example:
            >>> exporter = ExcelExporter()
            >>> warnings = exporter.validate_data(tenders)
            >>> for warning in warnings:
            ...     print(f"Warning: {warning}")
        """
        warnings = []
        
        if not ausschreibungen:
            warnings.append("No tenders provided")
            return warnings
        
        # Check for missing required fields
        for idx, tender in enumerate(ausschreibungen, 1):
            for field in REQUIRED_EXCEL_FIELDS:
                if not tender.get(field):
                    warnings.append(
                        f"Row {idx}: Missing required field '{field}'"
                    )
        
        # Check for very long text fields
        max_excel_cell_length = 32767
        for idx, tender in enumerate(ausschreibungen, 1):
            for key, value in tender.items():
                if isinstance(value, str) and len(value) > max_excel_cell_length:
                    warnings.append(
                        f"Row {idx}: Field '{key}' exceeds Excel cell limit "
                        f"({len(value)} chars)"
                    )
        
        if warnings:
            logger.warning(f"Data validation found {len(warnings)} issues")
        else:
            logger.debug("Data validation passed")
        
        return warnings
