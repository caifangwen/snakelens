from pydantic import BaseModel, Field, ConfigDict
from typing import Any
from uuid import uuid4
from snakelens.storage.store import now


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(
        default="default", pattern=r"^[\w -][\w .-]{0,62}[\w -]$|^[\w-]$"
    )
    url: str = ""
    urls: list[str] = []
    keywords: list[str] = []
    page_type: str = ""
    prefix: str = ""
    limit: int = Field(100, ge=1, le=10000)
    offset: int = Field(0, ge=0)
    fields: list[str] = []
    render: str = Field("auto", pattern="^(auto|static|dynamic)$")
    timeout: int = Field(18, ge=1, le=180)
    concurrency: int = Field(2, ge=1, le=8, strict=True)
    max_pages: int = Field(50, ge=1, le=500)
    depth: int = Field(0, ge=0, le=12)
    incremental: bool = False
    cache_only: bool = False
    force_refresh: bool = False
    output: str = ""
    file: str = ""
    job_id: str = Field("", pattern="^([a-f0-9]{32})?$")
    at: str = Field("09:00", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    frequency: str = Field("weekly", pattern="^(daily|weekly|monthly)$")
    confirm: bool = False
    row_ids: list[str] = []
    decision: str = ""
    destination: str = ""
    changes: dict[str, str] = {}
    task_ids: list[str] = []
    task_status: str = ""
    before: int = Field(0, ge=0)
    after: int = Field(0, ge=0)
    model_id: str = ""
    site: str = ""
    start_date: str = ""
    end_date: str = ""
    allow_ai: str = ""
    allow_google: bool = False
    split_date: str = ""
    days: int = Field(28, ge=1, le=3660)
    country: str = ""
    device: str = ""
    resume: bool = False
    dry_run: bool = False
    background: bool = False


class SEOIssue(BaseModel):
    issue_id: str
    issue_code: str
    category: str
    severity: str
    url: str
    page_type: str = ""
    keyword: str = ""
    region: str = ""
    evidence: Any
    source: str = "snapshot"
    recommendation: str
    confidence: float | None = None


class Result(BaseModel):
    schema_version: str = "1.0"
    request_id: str = Field(default_factory=lambda: uuid4().hex)
    job_id: str | None = None
    status: str = "completed"
    command: str
    project_id: str
    timestamp: str = Field(default_factory=now)
    data: list[dict] = []
    summary: dict = {}
    issues: list[SEOIssue] = []
    warnings: list[str] = []
    errors: list[dict] = []
    metadata: dict = {"rules": "1.1"}
    pagination: dict = {}
    issues_pagination: dict = {}
    artifacts: list[str] = []

    def fail(self, n, msg):
        self.status = "failed"
        self.metadata["exit_code"] = n
        self.errors.append(
            dict(
                error_code="SEO_" + str(n),
                message=msg,
                details={},
                retryable=n in (3, 5, 8),
                suggestion="检查参数、项目、访问权限和数据来源",
            )
        )
        return self


if __name__ == "__main__":
    from pathlib import Path
    import json

    Path("API_SCHEMA.json").write_text(
        json.dumps(
            {"input": Input.model_json_schema(), "result": Result.model_json_schema()},
            indent=2,
            ensure_ascii=False,
        ),
        "utf8",
    )
