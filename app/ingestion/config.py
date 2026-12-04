
"""
Configuration parameters for optional Gmail ingestion.

The CLI consumes a pre-issued token file; no browser OAuth flow runs.
"""

from typing import List
from pydantic import BaseModel, Field

class GmailConfig(BaseModel):
    token_file: str = Field(
        default="credentials/token.json"
    )

    scopes: List[str] = Field(
        default_factory=lambda: [
            "https://www.googleapis.com/auth/gmail.modify"
        ]
    )

    max_results: int = Field(default=10, ge=1, le=500)

    user_id: str = Field(default="me")

    use_mock_fallback: bool = Field(default=True)