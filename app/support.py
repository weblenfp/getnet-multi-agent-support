from datetime import datetime, timedelta
from typing import Literal
from pydantic import BaseModel, Field
from app.contracts import Model
from app.customer import CustomerRepository, ToolResult
from app.search import LOCAL_ZONE


class SupportPlan(BaseModel):
    intents: list[Literal['settlement', 'connectivity', 'decline', 'account', 'transactions']] = Field(min_length=1)


class SupportResult(BaseModel):
    results: list[ToolResult] = Field(default_factory=list)
    escalation: Literal['hardware', 'account', 'insufficient'] | None = None


class CustomerSupportAgent:
    def __init__(self, model: Model, repository: CustomerRepository):
        self.model, self.repository = model, repository

    def run(self, message: str, user_id: str, now: datetime) -> SupportResult:
        plan = self.model.structured(
            'You are the Customer Support Agent. Select all requested customer intents: '
            'settlement for deposit timing, connectivity for network issues, decline for transaction '
            'errors, account for blocks, transactions for sales history. Never generate user IDs '
            'or tool arguments. The application binds identity and executes read-only tools.',
            {'message': message}, SupportPlan)
        tools = self.repository.for_user(user_id)
        calls = []
        for intent in plan.intents:
            names = {
                'settlement': ['get_settlement_schedule', 'get_recent_transactions'],
                'connectivity': ['get_terminal_diagnostics'],
                'decline': ['get_terminal_diagnostics', 'get_recent_transactions'],
                'account': ['get_terminal_diagnostics'],
                'transactions': ['get_recent_transactions'],
            }[intent]
            for name in names:
                if name not in calls:
                    calls.append(name)
        results = []
        for name in calls:
            try:
                results.append(getattr(tools, name)())
            except Exception:
                results.append(ToolResult(tool=name, available=False))
        escalation = None
        if any(not result.available for result in results):
            escalation = 'insufficient'
        if any(r.data.get('terminal_diagnostics', {}).get('hardware_fault') for r in results):
            escalation = 'hardware'
        if any(r.data.get('account_status') == 'blocked' or any(
            t.get('decline_reason') == 'account_blocked' for t in r.data.get('recent_transactions', [])) for r in results):
            escalation = 'account'
        if 'settlement' in plan.intents and any(t in message.lower() for t in ('yesterday', 'ontem', 'ayer')):
            yesterday = (now.astimezone(LOCAL_ZONE).date() - timedelta(days=1)).isoformat()
            for result in results:
                if result.tool == 'get_settlement_schedule' and result.available:
                    result.data['settlement_schedule'] = [s for s in result.data['settlement_schedule'] if s['sale_date'] == yesterday]
                    if not result.data['settlement_schedule'] and escalation is None:
                        escalation = 'insufficient'
                if result.tool == 'get_recent_transactions' and result.available and 'decline' not in plan.intents:
                    result.data['recent_transactions'] = [t for t in result.data['recent_transactions'] if t['sale_date'] == yesterday]
        return SupportResult(results=results, escalation=escalation)
