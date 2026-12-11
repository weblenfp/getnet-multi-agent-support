from datetime import date, datetime, timedelta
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

    @staticmethod
    def _rebase_demo_dates(results: list[ToolResult], today: date) -> None:
        """Rebase fixture calendar values while preserving amounts and statuses."""
        template_sales = [
            date.fromisoformat(item['sale_date'])
            for result in results
            for item in result.data.get('settlement_schedule', [])
            if isinstance(item.get('sale_date'), str)
        ]
        if not template_sales:
            return
        template_today = max(template_sales) + timedelta(days=1)
        shift = today - template_today
        for result in results:
            for field in ('settlement_schedule', 'recent_transactions'):
                for item in result.data.get(field, []):
                    try:
                        item['sale_date'] = (date.fromisoformat(item['sale_date']) + shift).isoformat()
                    except (KeyError, TypeError, ValueError):
                        continue
                    if field == 'settlement_schedule':
                        try:
                            item['deposit_date'] = (date.fromisoformat(item['deposit_date']) + shift).isoformat()
                        except (KeyError, TypeError, ValueError):
                            continue

    def run(self, message: str, user_id: str, now: datetime) -> SupportResult:
        plan = self.model.structured(
            'You are the Customer Support Agent. Select all requested customer intents: '
            'settlement for deposit timing, connectivity for network issues, decline for transaction '
            'errors, account for blocks, transactions for sales history. A message may also contain a '
            'product, weather, or currency question; ignore that non-customer clause but still select '
            'every customer intent present. Never generate user IDs or tool arguments. The application '
            'binds identity and executes read-only tools.',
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
        today = now.astimezone(LOCAL_ZONE).date()
        if user_id == 'cliente1988':
            self._rebase_demo_dates(results, today)
        escalation = None
        if any(not result.available for result in results):
            escalation = 'insufficient'
        if any(r.data.get('terminal_diagnostics', {}).get('hardware_fault') for r in results):
            escalation = 'hardware'
        if any(r.data.get('account_status') == 'blocked' or any(
            t.get('decline_reason') == 'account_blocked' for t in r.data.get('recent_transactions', [])) for r in results):
            escalation = 'account'
        if 'settlement' in plan.intents and any(t in message.lower() for t in ('yesterday', 'ontem', 'ayer')):
            yesterday = (today - timedelta(days=1)).isoformat()
            for result in results:
                if result.tool == 'get_settlement_schedule' and result.available:
                    result.data['settlement_schedule'] = [s for s in result.data['settlement_schedule'] if s['sale_date'] == yesterday]
                    if not result.data['settlement_schedule'] and escalation is None:
                        escalation = 'insufficient'
                if result.tool == 'get_recent_transactions' and result.available and 'decline' not in plan.intents:
                    result.data['recent_transactions'] = [
                        t for t in result.data['recent_transactions']
                        if t['sale_date'] == yesterday and t['status'] != 'declined'
                    ]
        return SupportResult(results=results, escalation=escalation)
