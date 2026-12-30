"""Testes determinísticos do Citation Engine 3.2 (associação evidência → afirmação) e TLS da Mobile API."""
import pytest

from api.server import MobileAPIError, MobileAPIServer
from web_intelligence.citations import associate_and_cite
from web_intelligence.verification import EvidenceItem


def _sample_sources():
    return [
        EvidenceItem(
            1,
            "HARDWARE_COMPATIBILITY.md > ESP32",
            "HARDWARE_COMPATIBILITY.md",
            "local",
            "Os pinos GPIO da ESP32 operam em 3.3V. Nunca conecte 5V diretamente nos GPIOs.",
            "local",
            "electronics",
            True,
        ),
        EvidenceItem(
            2,
            "Docs Python 3.13",
            "https://docs.python.org/3.13/",
            "docs.python.org",
            "Python 3.13 introduziu suporte experimental ao modo free-threaded sem GIL.",
            "web",
            "official_docs",
            True,
            published_at="2025-10-07",
        ),
    ]


def test_citation_engine_inserts_grounded_citations_and_flags_unsupported():
    sources = _sample_sources()
    answer = (
        "Os pinos GPIO da ESP32 operam em 3.3V e não suportam 5V diretamente. "
        "Python 3.13 adicionou suporte experimental sem GIL. "
        "Amanhã provavelmente vai chover forte em Marte."
    )
    result = associate_and_cite(answer, sources)
    assert "[1]" in result.answer
    assert "[2]" in result.answer
    assert "Fontes:" in result.answer
    assert result.validation.broken_ids == ()
    assert result.validation.citation_precision == 1.0
    assert result.validation.citation_coverage == 1.0
    # A frase inventada sobre chuva em Marte deve ser sinalizada como unsupported.
    assert len(result.unsupported_claims) == 1
    assert "Marte" in result.unsupported_claims[0]


def test_citation_engine_does_not_cite_refusals_or_questions():
    sources = _sample_sources()
    res = associate_and_cite("Não tenho acesso a essa informação agora. Você quer buscar online?", sources)
    assert res.unsupported_claims == ()
    assert "[1]" not in res.answer.split("Fontes:")[0]


def test_citation_engine_handles_empty_sources():
    res = associate_and_cite("Resposta sem fontes disponíveis.", [])
    assert res.answer == "Resposta sem fontes disponíveis."
    assert res.unsupported_claims == ()
    assert res.validation.status == "valid"


def test_mobile_api_rejects_partial_tls_config():
    with pytest.raises(MobileAPIError, match="juntos"):
        MobileAPIServer(assistant=None, api_token="A" * 24, tls_certfile="cert.pem")
    with pytest.raises(MobileAPIError, match="juntos"):
        MobileAPIServer(assistant=None, api_token="A" * 24, tls_keyfile="key.pem")
    with pytest.raises(MobileAPIError, match="inválido"):
        MobileAPIServer(
            assistant=None,
            api_token="A" * 24,
            tls_certfile="nao_existe_cert.pem",
            tls_keyfile="nao_existe_key.pem",
        )
