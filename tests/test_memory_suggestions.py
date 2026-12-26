
import pytest

from memory.database import Database
from memory.memory_manager import MemoryManager
from memory.memory_suggestions import MemorySuggestions


@pytest.fixture
def suggestions():
    db = Database(":memory:")
    manager = MemoryManager(db)
    yield MemorySuggestions(manager), manager
    db.close()


def test_sugestao_nao_e_salva_automaticamente(suggestions):
    system, memory = suggestions

    system.suggest("Estou estudando Python")

    assert memory.list_memories() == []


def test_consultar_sugestao_pendente(suggestions):
    system, _ = suggestions

    system.suggest("Estou estudando Python", "programação")

    pending = system.pending()

    assert pending is not None
    assert pending.content == "Estou estudando Python"
    assert pending.category == "programação"


def test_confirmar_salva_memoria(suggestions):
    system, memory = suggestions

    system.suggest("Estou estudando Python", "programação")
    memory_id = system.confirm()

    assert memory_id == 1
    assert memory.list_memories() == [
        (1, "Estou estudando Python")
    ]
    assert system.pending() is None


def test_cancelar_descarta_sugestao(suggestions):
    system, memory = suggestions

    system.suggest("Informação temporária")

    assert system.cancel() is True
    assert system.pending() is None
    assert memory.list_memories() == []


def test_nao_permite_duas_sugestoes_pendentes(suggestions):
    system, _ = suggestions

    assert system.suggest("Primeira informação") is True
    assert system.suggest("Segunda informação") is False

    assert system.pending().content == "Primeira informação"


def test_nao_aceita_sugestao_vazia(suggestions):
    system, _ = suggestions

    assert system.suggest("   ") is False
    assert system.pending() is None


def test_cancelar_sem_sugestao(suggestions):
    system, _ = suggestions

    assert system.cancel() is False


def test_confirmar_sem_sugestao(suggestions):
    system, _ = suggestions

    assert system.confirm() is None


def test_categoria_vazia_recebe_categoria_geral(suggestions):
    system, _ = suggestions

    system.suggest("Informação de teste", " ")

    assert system.pending().category == "geral"
