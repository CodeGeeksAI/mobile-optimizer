"""Measure optional filters in the same scan, without retaining rejected files."""

from dataclasses import replace

from mobopt.android import file_dates


def relax(criteria):
    if criteria.source:
        yield "source", replace(criteria, source=None)
    if criteria.min_bytes is not None or criteria.max_bytes is not None:
        yield "size", replace(criteria, min_bytes=None, max_bytes=None)
    if criteria.name:
        yield "name", replace(criteria, name="", exact_name=False)
    if (
        criteria.date_from
        or criteria.date_to
        or criteria.exclude_month
        or criteria.exclude_year
        or criteria.date_basis != "auto"
        or criteria.latest
    ):
        yield (
            "date",
            replace(
                criteria,
                date_from=None,
                date_to=None,
                date_basis="auto",
                exclude_month=None,
                exclude_year=None,
                latest=None,
            ),
        )
    if criteria.extensions:
        yield "format", replace(criteria, extensions=())
    if criteria.category:
        yield "category", replace(criteria, category=None)


class Alternatives:
    def __init__(self, criteria):
        self.filters = dict(relax(criteria))
        self.counts = dict.fromkeys(self.filters, 0)

    def consider(self, match, file, classified):
        if match == "match":
            self.filters.clear()
            return
        for key, criteria in self.filters.items():
            # Ranking changes identities but can only cap the count.
            if criteria.limit and self.counts[key] >= criteria.limit:
                continue
            if file_dates.evaluate(criteria, file, classified)[0] == "match":
                self.counts[key] += 1

    def publish(self, report):
        choices = [
            {"relax": key, "count": self.counts[key], "criteria": criteria.report()}
            for key, criteria in self.filters.items()
            if self.counts[key]
        ][:3]
        if choices:
            report.data["alternatives"] = choices
            for choice in choices:
                report.notes.append(
                    f"Optional filter without {choice['relax']} constraints: "
                    f"{choice['count']} matches."
                )
