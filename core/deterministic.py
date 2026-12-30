"""Roteamento determinístico seguro (sem eval() nem execução de código arbitrário).

Resolve operações onde modelos locais 2B-3B erram com frequência:
- Aritmética básica via AST seguro (com limite de expoente contra DoS)
- Porcentagem simples (ex.: "25% de 360")
- Data e hora locais do sistema
"""
import ast
from datetime import datetime
import operator
import re
import unicodedata

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_MAX_EXPONENT = 100
_MAX_ABS_RESULT = 1e18

_PERCENT_RE = re.compile(
    r"^\s*(?:quanto\s+[eé]\s+)?(\d+(?:[.,]\d+)?)\s*%\s+de\s+(\d+(?:[.,]\d+)?)\s*\??\s*$",
    re.IGNORECASE,
)
_MATH_PREFIX_RE = re.compile(
    r"^\s*(?:quanto\s+[eé]|calcule|calcular|resolva)\s+(.+?)(?:\.\s*responda.*|\?.*)?$",
    re.IGNORECASE,
)
_RAW_MATH_RE = re.compile(r"^\s*[\d\s+\-*/()%.,^]+\s*\??\s*$")


def _norm(text: str) -> str:
    value = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in value if not unicodedata.combining(c)).strip()


def _format_number(val: int | float) -> str:
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    if isinstance(val, float):
        return f"{val:.6g}"
    return str(val)


def _eval_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ValueError("Expoente acima do limite seguro.")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("Divisão por zero.")
        result = _BIN_OPS[type(node.op)](left, right)
        if abs(result) > _MAX_ABS_RESULT:
            raise ValueError("Resultado excede o limite seguro.")
        return result
    raise ValueError("Expressão não permitida.")


def safe_eval_math(expr: str) -> str | None:
    """Avalia expressão aritmética simples via AST seguro. Retorna None se não for matemática."""
    candidate = expr.strip().rstrip("?").strip()
    if not candidate:
        return None
    candidate = candidate.replace("^", "**")
    if "," in candidate and "." not in candidate:
        # Só converte vírgula decimal quando estiver entre dígitos.
        candidate = re.sub(r"(\d),(\d)", r"\1.\2", candidate)
    if not re.fullmatch(r"[\d\s+\-*/().]+", candidate):
        return None
    if not any(op in candidate for op in "+-*/"):
        return None
    try:
        tree = ast.parse(candidate, mode="eval")
        value = _eval_node(tree)
    except (SyntaxError, ValueError, OverflowError, ZeroDivisionError):
        return None
    return _format_number(value)


def try_deterministic_answer(user_text: str, now: datetime | None = None) -> tuple[str, str] | None:
    """Tenta responder deterministicamente. Retorna (tool_name, resposta) ou None."""
    text = user_text.strip()
    if not text or len(text) > 160:
        return None
    n = _norm(text)

    # Data e hora locais (apenas perguntas diretas)
    if any(p in n for p in ("que horas sao", "hora atual", "horario atual")):
        dt = now or datetime.now()
        return ("clock.time", f"Agora são {dt:%H:%M} (horário local do sistema).")
    if any(p in n for p in ("que dia e hoje", "data de hoje", "qual a data atual", "data atual")):
        dt = now or datetime.now()
        return ("clock.date", f"Hoje é {dt:%d/%m/%Y} (data local do sistema).")

    # Porcentagem simples
    mp = _PERCENT_RE.match(text)
    if mp:
        pct = float(mp.group(1).replace(",", "."))
        base = float(mp.group(2).replace(",", "."))
        return ("math.percent", _format_number((pct / 100.0) * base))

    # Expressão aritmética explícita (evita capturar perguntas abertas como Lei de Ohm)
    mm = _MATH_PREFIX_RE.match(text)
    if mm:
        expr = mm.group(1).strip()
        expr = re.sub(r"\belevado\s+a\b", "**", expr, flags=re.IGNORECASE)
        res = safe_eval_math(expr)
        if res is not None:
            return ("math.eval", res)

    if _RAW_MATH_RE.match(text):
        res = safe_eval_math(text)
        if res is not None:
            return ("math.eval", res)

    return None
