from src.components.ui import sales_view
from src.components.ui.page_context import render_custom

render_custom(
    sales_view.render,
    "Penjualan",
    sales_view.DESCRIPTION,
    1,
    list(sales_view.SECTION_TITLES.items()),
)