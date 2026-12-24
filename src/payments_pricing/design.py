"""One set of colours, fonts and words for every output. Rules for using them: docs/design_system.md."""

NAVY = "#14233A"  # Headers, titles, total cost
TEXT = "#2B3B52"
MUTED = "#55657A"  # Notes. 5.6:1 against the page colour
FEE = "#1F5FA8"  # Explicit fee, and the default single series
FX = "#1A9385"  # Exchange-rate margin, always
AMBER = "#C9762B"  # Illustrative assumptions, or the one item a chart is about
AMBER_TEXT = "#9A5313"  # The same meaning in text, dark enough to read
AMBER_SOFT = "#FBF4EA"
GREY = "#6B7A90"  # Context: comparisons, targets, earlier periods
BLUE_GREY = "#7A94B8"  # The other bars, when one is highlighted
LINE = "#DDE4EC"
SOFT = "#EEF2F7"
PAGE = "#F3F5F8"
UK, GERMANY, OTHERS = NAVY, "#2F7FD1", "#8593A3"

FONT = "Segoe UI"
FONT_BOLD = "Segoe UI Semibold"

SOURCE = "Source: The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org"


def bare(colour: str) -> str:
    """Word and PowerPoint want colours without the hash."""
    return colour.removeprefix("#")
