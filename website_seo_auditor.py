from service import execute, Input, Result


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

    def export_report(self, output: str) -> Result:
        return self.call("report export", output=output)
