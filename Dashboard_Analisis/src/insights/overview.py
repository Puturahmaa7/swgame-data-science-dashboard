from __future__ import annotations
from src.insights import menu as menu_insights
from src.insights import meta, opname, sales, stock
from src.insights.core import LEVEL_ORDER, Insights

DOMAINS = [
    ("sales", ("trend", "zero_days", "bon", "branch_gap", "cancel")),
    ("menu", ("headline", "inactive", "food_cost")),
    ("stock", ("urgent", "critical_menu", "headline")),
    ("opname", ("headline", "value", "repeat_item")),
    ("quality", ("headline", "check", "freshness")),
]


def _best(insights, priority_tags):
    """Pilih temuan dengan tingkat prioritas tertinggi."""

    candidates = [
        finding
        for finding in insights.findings
        if finding.tag in priority_tags
    ]

    return min(
        candidates,
        key=lambda finding: (
            LEVEL_ORDER[finding.level],
            priority_tags.index(finding.tag),
        ),
        default=None,
    )


def build(view) -> Insights:

    domain_insights = {
        "sales": sales.build(view),
        "menu": menu_insights.build(view, heavy=True),
        "stock": stock.forecast(view),
        "opname": opname.build(view),
        "quality": meta.quality(view),
    }

    ins = Insights(
        keep_order=True,
        one_action_per_page=True,
        scope=(
            f"Cabang: {view.scope_label}. "
            f"Analisis penjualan menggunakan periode {view.period_text}. "
            "Analisis menu, stok, dan stock opname menggunakan "
            "seluruh periode analisis."
        ),
    )

    sales_insights = domain_insights["sales"]

    sales_headline = next(
        (
            finding
            for finding in sales_insights.findings
            if finding.tag == "headline"
        ),
        None,
    )

    if sales_headline:
        ins.add(
            sales_headline.level,
            sales_headline.text,
            "headline",
        )

    for domain, priority_tags in DOMAINS:
        domain_result = domain_insights[domain]

        selected_finding = _best(
            domain_result,
            priority_tags,
        )

        if selected_finding is None:
            continue

        if domain == "quality" and selected_finding.level == "good":
            continue

        finding_tag = f"{domain}:{selected_finding.tag}"

        finding_text = selected_finding.text

        if domain == "quality":
            finding_text += (
                " Lihat halaman Kualitas Data untuk penjelasan lebih lanjut."
            )

        ins.add(
            selected_finding.level,
            finding_text,
            finding_tag,
        )

        for action in domain_result.actions:
            if action.tag != selected_finding.tag:
                continue

            action_text = action.text

            if action.page and action.page not in action_text:
                action_text += f" (lihat halaman {action.page})"

            ins.act(
                action.when,
                action_text,
                finding_tag,
                action.page,
            )

    ins.note(
        "Ringkasan ini menampilkan maksimal satu temuan utama dari "
        "setiap area analisis. Buka halaman terkait untuk melihat "
        "temuan, rekomendasi, dan dasar penilaiannya secara lengkap."
    )

    return ins