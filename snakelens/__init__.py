from snakelens.core.service import execute, Input, Result


class SEOClient:
    def __init__(self, project: str = "default"):
        self.project = Input(project=project).project

    def call(self, command: str, **options) -> Result:
        return execute(command, Input(project=self.project, **options))

    def audit_page(
        self, url: str, keywords: list[str] | None = None, **options
    ) -> Result:
        return self.call("audit page", url=url, keywords=keywords or [], **options)

    def crawl_website(self, url: str, **options) -> Result:
        return self.call("crawl website", url=url, **options)

    def compare_snapshots(
        self, url: str, before: int = 0, after: int = 0, **options
    ) -> Result:
        return self.call(
            "history compare", url=url, before=before, after=after, **options
        )

    def compare_gsc(self, split_date: str, days: int = 28, **options) -> Result:
        return self.call("gsc compare", split_date=split_date, days=days, **options)

    def export_report(self, output: str) -> Result:
        return self.call("report export", output=output)
