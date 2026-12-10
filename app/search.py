"""Bounded DuckDuckGo search with conservative freshness validation."""
from datetime import datetime, timedelta
from multiprocessing import get_context
import re
from zoneinfo import ZoneInfo
import httpx
from app.contracts import Evidence, Source

LOCAL_ZONE = ZoneInfo('America/Sao_Paulo')
CURRENCY_PAIR = re.compile(r'\b([A-Z]{3})/([A-Z]{3})\b')


def _currency_quote(pair: str, timeout: float) -> dict | None:
    base, target = pair.split('/')
    url = f'https://api.frankfurter.dev/v1/latest?base={base}&symbols={target}'
    try:
        response = httpx.get(url, timeout=min(timeout, 5))
        response.raise_for_status()
        payload = response.json()
        quote_date = str(payload['date'])
        rate = float(payload['rates'][target])
        if not quote_date or rate <= 0:
            return None
        return {
            'title': f'{pair} exchange rate',
            'href': url,
            'body': f'{pair} quote date {quote_date}: 1 {base} = {rate} {target}.',
            'quote_date': quote_date,
        }
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        return None


def _search_worker(connection, query, timeout):
    try:
        pair_match = CURRENCY_PAIR.search(query)
        if pair_match:
            quote = _currency_quote(pair_match.group(), timeout)
            if quote:
                connection.send([quote])
                return
        from duckduckgo_search import DDGS
        with DDGS(timeout=timeout) as engine:
            connection.send(list(engine.text(query, max_results=5, timelimit='d')))
    except Exception:
        connection.send([])
    finally:
        connection.close()


class DuckDuckGoSearch:
    def __init__(self, timeout: float = 8):
        self.timeout = timeout

    def search(self, query: str) -> list[dict]:
        # A process bounds the entire call and is terminated on timeout; no orphaned threads.
        context = get_context('spawn')
        reader, writer = context.Pipe(duplex=False)
        worker = context.Process(target=_search_worker, args=(writer, query, self.timeout), daemon=True)
        worker.start()
        writer.close()
        try:
            if not reader.poll(self.timeout):
                return []
            return reader.recv()
        except (EOFError, OSError):
            return []
        finally:
            reader.close()
            worker.join(.1)
            if worker.is_alive():
                worker.terminate()
                worker.join(1)
            worker.close()


def search_context(message: str, kind: str, query: str, now: datetime) -> tuple[str, str]:
    local = now.astimezone(LOCAL_ZONE)
    tomorrow = any(word in message.lower() for word in ('tomorrow', 'amanhã', 'mañana'))
    target = (local.date() + timedelta(days=1 if tomorrow else 0)).isoformat()
    if kind == 'currency':
        # Explicit pairs in the router's query are retained; the default is EUR/BRL.
        import re
        pair = re.search(r'\b[A-Z]{3}/[A-Z]{3}\b', query)
        query = f'{query} {pair.group() if pair else "EUR/BRL"} exchange rate quote {local.date().isoformat()}'
        target = local.date().isoformat()
    else:
        query = f'{query} weather forecast {target}'
    return query, target


def fresh_evidence(results: list[dict], kind: str, target: str, now: datetime) -> list[Evidence]:
    evidence = []
    for result in results[:5]:
        text = str(result.get('body', ''))[:6000]
        title = str(result.get('title', ''))[:300]
        url = str(result.get('href', ''))
        if not url.startswith(('https://', 'http://')):
            continue
        if kind == 'currency':
            quote_date = str(result.get('quote_date', ''))
            if quote_date:
                try:
                    age = datetime.fromisoformat(target).date() - datetime.fromisoformat(quote_date).date()
                except ValueError:
                    continue
                if age < timedelta(0) or age > timedelta(days=2):
                    continue
            elif target not in text:
                continue
            if not any(char.isdigit() for char in text.replace(target, '')):
                continue
        elif target not in text:
            continue
        evidence.append(Evidence(text=text, source=Source(url=url, title=title, retrieved_at=now)))
    return evidence
