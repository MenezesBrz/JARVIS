
from core.memory_analyzer import MemoryAnalyzer


def test_identifica_estudos():
    analyzer = MemoryAnalyzer()

    result = analyzer.analyze("Estou estudando Python")

    assert result == ("estudos", "Estou estudando Python")


def test_identifica_projeto():
    analyzer = MemoryAnalyzer()

    result = analyzer.analyze("Meu projeto atual é o JARVIS")

    assert result == ("projetos", "Meu projeto atual é o JARVIS")


def test_identifica_preferencia():
    analyzer = MemoryAnalyzer()

    result = analyzer.analyze("Gosto de trabalhar com Arduino")

    assert result == ("preferencias", "Gosto de trabalhar com Arduino")


def test_identifica_objetivo():
    analyzer = MemoryAnalyzer()

    result = analyzer.analyze("Quero trabalhar com desenvolvimento de sistemas")

    assert result == (
        "objetivos",
        "Quero trabalhar com desenvolvimento de sistemas",
    )


def test_ignora_pergunta_matematica():
    analyzer = MemoryAnalyzer()

    assert analyzer.analyze("Quanto é 10 + 10?") is None


def test_ignora_pergunta_informativa():
    analyzer = MemoryAnalyzer()

    assert analyzer.analyze("Qual é a capital da França?") is None


def test_ignora_texto_vazio():
    analyzer = MemoryAnalyzer()

    assert analyzer.analyze("   ") is None


def test_ignora_texto_muito_longo():
    analyzer = MemoryAnalyzer()

    assert analyzer.analyze("Estou estudando " + "Python " * 200) is None


def test_reconhece_texto_sem_acentos():
    analyzer = MemoryAnalyzer()

    result = analyzer.analyze("Meu objetivo e aprender Python")

    assert result == ("objetivos", "Meu objetivo e aprender Python")
