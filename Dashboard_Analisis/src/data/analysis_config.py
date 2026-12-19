from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional

TZ_NAME = "Asia/Makassar"
DEFAULT_SCHEMA = "analytics"
BRANCHES = ("Bedugul", "Nangka")
GABUNGAN = "Gabungan"


def valid_schema(name: str) -> str:
    is_valid = re.fullmatch(
        r"[a-z_][a-z0-9_]{0,40}",
        name or ""
    )

    if not is_valid:
        raise ValueError(
            "Nama skema hanya boleh huruf kecil, angka, "
            "dan garis bawah."
        )

    return name


@dataclass(frozen=True)
class AppSettings:
    schema: str = DEFAULT_SCHEMA
    run_timeout_minutes: int = 15
    retry_after_minutes: int = 30

    @classmethod
    def from_mapping(
        cls,
        m: Optional[Mapping[str, Any]]
    ) -> "AppSettings":
        settings_mapping = dict(m or {})

        allowed_fields = set(cls.__dataclass_fields__)

        settings = cls(
            **{
                key: value
                for key, value in settings_mapping.items()
                if key in allowed_fields
            }
        )

        valid_schema(settings.schema)

        if (
            settings.run_timeout_minutes < 1
            or settings.retry_after_minutes < 0
        ):
            raise ValueError(
                "Nilai pengaturan [analysis] tidak valid."
            )

        return settings