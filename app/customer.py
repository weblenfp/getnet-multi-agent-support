"""Validated demo records and request-bound, read-only customer tools."""
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field


class Settlement(BaseModel):
    sale_date: date
    deposit_date: date
    amount: Decimal = Field(ge=0)
    currency: str
    status: Literal['pending', 'paid']


class Diagnostics(BaseModel):
    terminal_id: str
    connectivity: str
    hardware_fault: bool
    steps: list[str] = Field(default_factory=list)


class Transaction(BaseModel):
    transaction_id: str
    sale_date: date
    amount: Decimal = Field(ge=0)
    currency: str
    status: Literal['approved', 'declined', 'pending']
    decline_reason: str | None = None


class CustomerRecord(BaseModel):
    account_status: Literal['active', 'blocked'] | None = None
    settlement_schedule: list[Settlement] | None = None
    terminal_diagnostics: Diagnostics | None = None
    recent_transactions: list[Transaction] | None = None


class ToolResult(BaseModel):
    tool: str
    available: bool
    data: dict = Field(default_factory=dict)


class CustomerRepository:
    def __init__(self, path: Path):
        raw = json.loads(path.read_text(encoding='utf-8'))
        self._records = {key: CustomerRecord.model_validate(value) for key, value in raw.items()}

    def for_user(self, user_id: str):
        record = self._records.get(user_id)
        # Copy on binding and output; callers cannot mutate repository records.
        return BoundCustomerTools(record.model_copy(deep=True) if record else None)


class BoundCustomerTools:
    def __init__(self, record: CustomerRecord | None):
        self._record = record

    def _get(self, field: str, tool: str) -> ToolResult:
        if self._record is None or getattr(self._record, field) is None or self._record.account_status is None:
            return ToolResult(tool=tool, available=False)
        return ToolResult(tool=tool, available=True, data={
            field: self._record.model_dump(mode='json')[field],
            'account_status': self._record.account_status,
        })

    def get_settlement_schedule(self) -> ToolResult:
        return self._get('settlement_schedule', 'get_settlement_schedule')

    def get_terminal_diagnostics(self) -> ToolResult:
        return self._get('terminal_diagnostics', 'get_terminal_diagnostics')

    def get_recent_transactions(self) -> ToolResult:
        return self._get('recent_transactions', 'get_recent_transactions')
