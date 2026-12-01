"""Testes unitários mockados para os coletores freelance."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from src.collectors.freelas99 import Freelas99Collector
from src.collectors.freelancer import FreelancerCollector
from src.collectors.himalayas import HimalayasCollector
from src.collectors.reddit_freelance import RedditFreelanceCollector


def _recent_dt(days_ago: int = 2) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days_ago)


def test_freelas99_coleta_html_e_sanitiza_links():
    recent_ms = int(_recent_dt(2).timestamp() * 1000)
    expired_ms = int(_recent_dt(30).timestamp() * 1000)

    html = f"""
    <ul>
      <li class=" result-item " data-id="901" data-nome="Automação em Python com Selenium">
        <h1 class="title">
          <a href="/project/automacao-python-901?utm_source=portal&ref=home">Automação em Python com Selenium</a>
        </h1>
        <p class="item-text information">Web, Mobile &amp; Software | Intermediário | R$ 800 - R$ 1.200</p>
        <b class="datetime" cp-datetime="{recent_ms}">há 2 dias</b>
        <div class="item-text description">
          Precisamos de script em <b>Python</b> para coleta diária.
        </div>
        <a class="habilidade">Python</a>
        <a class="habilidade">Selenium</a>
      </li>
      <li class=" result-item " data-id="902" data-nome="Projeto antigo expirado">
        <h1 class="title"><a href="/project/antigo-902">Projeto antigo expirado</a></h1>
        <p class="item-text information">TI</p>
        <b class="datetime" cp-datetime="{expired_ms}">há 30 dias</b>
        <div class="item-text description">Antigo</div>
      </li>
    </ul>
    """
    client = MagicMock()
    resp = MagicMock(status_code=200, text=html)
    client.get.return_value = resp

    collector = Freelas99Collector(client=client)
    vagas = collector.coletar(["python"])

    assert len(vagas) == 1
    v = vagas[0]
    assert v.fonte == "99freelas"
    assert v.tipo_oportunidade == "FREELANCE"
    assert v.id_externo == "901"
    assert v.titulo == "Automação em Python com Selenium"
    assert v.link == "https://www.99freelas.com.br/project/automacao-python-901"
    assert v.salario_bruto_texto == "R$ 800 - R$ 1.200"
    assert "Python" in (v.descricao or "")
    assert v.atributos_extras["skills"] == ["Python", "Selenium"]


def test_freelancer_normaliza_moeda_e_tipo_fixo_ou_hora():
    recent_ts = int(_recent_dt(1).timestamp())
    payload = {
        "status": "success",
        "result": {
            "projects": [
                {
                    "id": 401,
                    "title": "Build REST API in FastAPI",
                    "description": "<p>Create endpoints and PostgreSQL schema.</p>",
                    "seo_url": "python/build-rest-api-401?utm_campaign=feed",
                    "submitdate": recent_ts,
                    "owner_id": 88,
                    "type": "fixed",
                    "currency": {"code": "USD", "sign": "$"},
                    "budget": {"minimum": 250.0, "maximum": 750.0},
                },
                {
                    "id": 402,
                    "title": "SQL Performance Tuning",
                    "preview_description": "Optimize slow queries",
                    "seo_url": "sql/tuning-402",
                    "submitdate": recent_ts,
                    "type": "hourly",
                    "currency": {"code": "GBP", "sign": "£"},
                    "budget": {"minimum": 25.0, "maximum": 40.0},
                },
            ]
        },
    }
    client = MagicMock()
    resp = MagicMock(status_code=200)
    resp.json.return_value = payload
    client.get.return_value = resp

    collector = FreelancerCollector(client=client)
    vagas = collector.coletar(["python"])

    assert len(vagas) == 2
    v1, v2 = vagas
    assert v1.fonte == "freelancer"
    assert v1.tipo_oportunidade == "FREELANCE"
    assert v1.salario_bruto_texto == "USD 250 - 750 (Fixo)"
    assert v1.salario_min == 250.0
    assert v1.salario_max == 750.0
    assert v1.link == "https://www.freelancer.com/projects/python/build-rest-api-401"
    assert v2.salario_bruto_texto == "GBP 25 - 40 /h"


def test_reddit_aceita_apenas_hiring_e_faz_uma_req_por_subreddit():
    recent_iso = _recent_dt(1).isoformat()
    atom_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>t3_100</id>
        <title>[Hiring] Python scraping developer needed - USD 300</title>
        <link href="https://www.reddit.com/r/forhire/comments/100/?utm_source=rss" />
        <updated>{recent_iso}</updated>
        <author><name>/u/client_one</name></author>
        <content type="html">&lt;p&gt;Looking for a Python automation expert.&lt;/p&gt;</content>
      </entry>
      <entry>
        <id>t3_101</id>
        <title>[For Hire] Senior Python &amp; Django Developer</title>
        <link href="https://www.reddit.com/r/forhire/comments/101/" />
        <updated>{recent_iso}</updated>
        <author><name>/u/dev_self</name></author>
        <content type="html">&lt;p&gt;Available for hire.&lt;/p&gt;</content>
      </entry>
      <entry>
        <id>t3_102</id>
        <title>[Hiring] Video editor for YouTube</title>
        <link href="https://www.reddit.com/r/forhire/comments/102/" />
        <updated>{recent_iso}</updated>
        <content type="html">&lt;p&gt;Premiere Pro needed.&lt;/p&gt;</content>
      </entry>
    </feed>
    """
    client = MagicMock()
    client.get.return_value = MagicMock(status_code=200, text=atom_xml)

    collector = RedditFreelanceCollector(subreddits=["forhire", "freelance_forhire"], client=client)
    vagas = collector.coletar(["python", "django"])

    # 1 requisição por subreddit, independente da quantidade de termos
    assert client.get.call_count == 2
    assert len(vagas) == 1
    v = vagas[0]
    assert v.fonte == "reddit"
    assert v.tipo_oportunidade == "FREELANCE"
    assert "[Hiring]" in v.titulo
    assert v.link == "https://www.reddit.com/r/forhire/comments/100/"
    assert v.empresa == "r/forhire (client_one)"


def test_himalayas_filtra_tipo_contrato_e_restricao_geografica():
    recent_ts = int(_recent_dt(2).timestamp())
    future_expiry = int((_recent_dt(0) + timedelta(days=20)).timestamp())
    payload = {
        "jobs": [
            {
                "guid": "him-1",
                "title": "Python Backend Engineer",
                "companyName": "Global Tech",
                "employmentType": "Contractor",
                "locationRestrictions": ["Worldwide"],
                "minSalary": 45,
                "maxSalary": 65,
                "currency": "USD",
                "salaryPeriod": "hourly",
                "pubDate": recent_ts,
                "expiryDate": future_expiry,
                "applicationLink": "https://himalayas.app/jobs/him-1?ref=api",
                "description": "<p>Async Python and FastAPI.</p>",
            },
            {
                "guid": "him-2",
                "title": "Python Data Engineer",
                "companyName": "US Corp",
                "employmentType": "Contractor",
                "locationRestrictions": ["United States"],
                "pubDate": recent_ts,
                "applicationLink": "https://himalayas.app/jobs/him-2",
                "description": "Python ETL",
            },
            {
                "guid": "him-3",
                "title": "Python Full-Time Staff",
                "companyName": "Global Corp",
                "employmentType": "Full Time",
                "locationRestrictions": [],
                "pubDate": recent_ts,
                "applicationLink": "https://himalayas.app/jobs/him-3",
                "description": "Python",
            },
            {
                "guid": "him-4",
                "title": "Part-Time SQL Analyst",
                "companyName": "LatAm Data",
                "employmentType": "Part Time",
                "locationRestrictions": ["Brazil", "LatAm"],
                "pubDate": recent_ts,
                "applicationLink": "https://himalayas.app/jobs/him-4",
                "description": "SQL dashboards and Python scripts.",
            },
        ]
    }
    client = MagicMock()
    resp = MagicMock(status_code=200)
    resp.json.return_value = payload
    client.get.return_value = resp

    collector = HimalayasCollector(client=client)
    vagas = collector.coletar(["python"])

    assert [v.id_externo for v in vagas] == ["him-1", "him-4"]
    assert all(v.fonte == "himalayas" and v.tipo_oportunidade == "FREELANCE" for v in vagas)
    assert vagas[0].salario_bruto_texto == "USD 45 - 65 /h"
    assert vagas[0].link == "https://himalayas.app/jobs/him-1"
