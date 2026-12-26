
import pytest

from memory.database import Database
from memory.memory_manager import MemoryManager


@pytest.fixture
def memory():
    db = Database(":memory:")
    manager = MemoryManager(db)
    yield manager
    db.close()


def test_memoria_duplicada_com_diferenca_de_acentos(memory):
    first_id = memory.remember("Eletrônica é interessante")
    second_id = memory.remember("  ELETRONICA é INTERESSANTE  ")

    assert first_id == second_id
    assert len(memory.list_memories()) == 1


def test_memoria_e_salva_com_categoria(memory):
    memory.remember("Estou estudando Python", "programação")

    memories = memory.list_memories_with_categories()

    assert len(memories) == 1
    assert memories[0][1] == "programação"
    assert memories[0][2] == "Estou estudando Python"


def test_busca_prioriza_memoria_relevante(memory):
    memory.remember("Tenho um projeto de Arduino")
    memory.remember("Estou aprendendo Python")
    memory.remember("Quero montar um circuito eletrônico")

    results = memory.facts_for_prompt("Quero estudar Python")

    assert results[0] == "Estou aprendendo Python"


def test_limite_de_memorias(memory):
    manager = MemoryManager(memory._db, prompt_limit=2)

    manager.remember("Memória um")
    manager.remember("Memória dois")
    manager.remember("Memória três")

    results = manager.facts_for_prompt()

    assert len(results) == 2
    assert results == ["Memória dois", "Memória três"]


def test_sem_pergunta_retorna_memorias_mais_recentes(memory):
    memory.remember("Primeira memória")
    memory.remember("Segunda memória")
    memory.remember("Terceira memória")

    results = memory.facts_for_prompt()

    assert results == [
        "Primeira memória",
        "Segunda memória",
        "Terceira memória",
    ]


def test_excluir_memoria(memory):
    memory_id = memory.remember("Memória temporária")

    result = memory.forget(memory_id)

    assert result is True
    assert memory.list_memories() == []


def test_busca_por_categoria(memory):
    memory.remember("Estou estudando sensores", "eletrônica")
    memory.remember("Estou estudando listas", "python")

    results = memory.facts_for_prompt("Quero aprender eletrônica")

    assert results == ["Estou estudando sensores"]
