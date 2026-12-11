from datetime import datetime, timezone
from app.search import _currency_quote, _search_worker, _weather_forecast, search_context, fresh_evidence, DuckDuckGoSearch

NOW = datetime(2026, 12, 10, 1, tzinfo=timezone.utc)  # still Dec 9 in São Paulo


def test_relative_dates_and_pair():
    query, date = search_context("What's the weather forecast in Porto Alegre tomorrow?", 'weather', 'Porto Alegre Brazil', NOW)
    assert date == '2026-12-10'
    assert 'Porto Alegre Brazil' in query and date in query
    query, date = search_context("What's the euro exchange rate today?", 'currency', 'euro', NOW)
    assert date == '2026-12-09' and 'EUR/BRL' in query
    query, _ = search_context('Euro to dollars?', 'currency', 'EUR/USD', NOW)
    assert 'EUR/USD' in query and 'EUR/BRL' not in query


def test_stale_and_absent_evidence():
    results = [
        {'href': 'https://weather.example', 'title': 'forecast', 'body': '2026-12-10 Porto Alegre forecast: rain, 23 C.'},
        {'href': 'https://old.example', 'body': '2026-12-08 Porto Alegre rain'},
        {'href': 'javascript:bad()', 'body': '2026-12-10 rain'},
    ]
    evidence = fresh_evidence(results, 'weather', '2026-12-10', NOW)
    assert len(evidence) == 1 and evidence[0].source.retrieved_at == NOW
    assert fresh_evidence([], 'currency', '2026-12-09', NOW) == []


def test_currency_quote_accepts_latest_available_prior_day():
    results = [{
        'href': 'https://api.frankfurter.dev/v1/latest?base=EUR&symbols=BRL',
        'title': 'EUR/BRL exchange rate',
        'body': 'EUR/BRL quote date 2026-12-09: 1 EUR = 6.1893 BRL.',
        'quote_date': '2026-12-09',
    }]
    evidence = fresh_evidence(results, 'currency', '2026-12-10', NOW)
    assert len(evidence) == 1
    assert evidence[0].text == results[0]['body']


def test_currency_quote_uses_authoritative_api(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {'date': '2026-12-09', 'rates': {'BRL': 6.1893}}

    def get(url, timeout):
        assert url == 'https://api.frankfurter.dev/v1/latest?base=EUR&symbols=BRL'
        assert timeout == 5
        return Response()

    monkeypatch.setattr('app.search.httpx.get', get)
    assert _currency_quote('EUR/BRL', 8) == {
        'title': 'EUR/BRL exchange rate',
        'href': 'https://api.frankfurter.dev/v1/latest?base=EUR&symbols=BRL',
        'body': 'EUR/BRL quote date 2026-12-09: 1 EUR = 6.1893 BRL.',
        'quote_date': '2026-12-09',
    }


def test_weather_forecast_uses_open_meteo(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                'daily': {
                    'time': ['2026-12-11'],
                    'temperature_2m_min': [18.0],
                    'temperature_2m_max': [23.0],
                    'weather_code': [61],
                }
            }

    def get(url, timeout):
        assert url.startswith('https://api.open-meteo.com/v1/forecast?')
        assert 'start_date=2026-12-11' in url and 'end_date=2026-12-11' in url
        assert timeout == 5
        return Response()

    monkeypatch.setattr('app.search.httpx.get', get)
    result = _weather_forecast('Porto Alegre Brazil weather forecast 2026-12-11', 8)
    assert result['href'].startswith('https://api.open-meteo.com/')
    assert '2026-12-11' in result['body']
    assert 'slight rain (WMO weather code 61)' in result['body']


def test_weather_falls_back_to_ddgs_when_open_meteo_fails(monkeypatch):
    class Connection:
        def __init__(self): self.value = None
        def send(self, value): self.value = value
        def close(self): pass

    class Engine:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def text(self, query, max_results, timelimit):
            assert max_results == 5 and timelimit == 'd'
            return [{'href': 'https://weather.example', 'title': 'fallback',
                     'body': '2026-12-11 Porto Alegre forecast: rain'}]

    monkeypatch.setattr('app.search._weather_forecast', lambda query, timeout: None)
    monkeypatch.setattr('ddgs.DDGS', lambda timeout: Engine())
    connection = Connection()
    _search_worker(connection, 'Porto Alegre weather forecast 2026-12-11', 8)
    assert connection.value[0]['title'] == 'fallback'


def test_first_party_currency_lookup_does_not_require_worker_process(monkeypatch):
    quote = {'title': 'EUR/BRL exchange rate', 'href': 'https://api.frankfurter.dev/v1/latest',
             'body': 'EUR/BRL quote date 2026-12-09: 1 EUR = 6.1893 BRL.',
             'quote_date': '2026-12-09'}
    monkeypatch.setattr('app.search._currency_quote', lambda pair, timeout: quote)
    monkeypatch.setattr('app.search.get_context', lambda _: (_ for _ in ()).throw(
        AssertionError('first-party lookups should not spawn a worker')))
    assert DuckDuckGoSearch().search('EUR/BRL exchange rate quote 2026-12-10') == [quote]


def test_failed_search_is_bounded(monkeypatch):
    class Pipe:
        def close(self): pass
        def poll(self, timeout): return False
    class Worker:
        stopped = False
        def start(self): pass
        def join(self, timeout): pass
        def is_alive(self): return not self.stopped
        def terminate(self): self.stopped = True
        def close(self): assert self.stopped
    worker = Worker()
    class Context:
        def Pipe(self, duplex): return Pipe(), Pipe()
        def Process(self, **kwargs): return worker
    monkeypatch.setattr('app.search.get_context', lambda _: Context())
    assert DuckDuckGoSearch(.01).search('weather') == []
    assert worker.stopped
