"""Optional arithmetic tools. Only the model selects the operation and operands."""

import argparse
import json
from evolution import choose, request

SYSTEM = """Devuelve solo un objeto JSON con op, args y answer. Elige una herramienta si procede.
Para cantidad por precio más gastos usa {"op":"mul_add","args":[cantidad,precio,gastos],"answer":""}.
Para sum(range(inicio,fin,paso)) usa op range_sum con esos tres enteros (fin excluido).
Para el k-ésimo mayor usa op rank y args [k, ...todos los valores].
Para el resto usa op text, args [] y answer con la respuesta literal solicitada sin comentarios.
En extracciones de registros copia exactamente el dato pedido, conserva ceros iniciales."""


def calculate(obj):
    op, a = obj["op"], obj["args"]
    if (
        not isinstance(a, list)
        or len(a) > 101
        or any(type(n) is not int or abs(n) > 10**9 for n in a)
    ):
        raise ValueError("Argumentos fuera de rango")
    if op == "text" and isinstance(obj["answer"], str):
        return obj["answer"].strip()
    if op == "mul_add" and len(a) == 3:
        return str(a[0] * a[1] + a[2])
    if op == "rank" and len(a) >= 2 and 1 <= a[0] < len(a):
        return str(sorted(a[1:], reverse=True)[a[0] - 1])
    if op == "range_sum" and len(a) == 3 and a[2]:
        seq = range(*a)
        return str(len(seq) * (seq[0] + seq[-1]) // 2 if seq else 0)
    raise ValueError("Operación inválida")


def solve(port, model, prompt):
    data = dict(
        model=model,
        temperature=0,
        max_tokens=384,
        stream=False,
        messages=[
            dict(role="system", content=SYSTEM),
            dict(role="user", content=prompt),
        ],
        response_format=dict(type="json_object"),
        chat_template_kwargs=dict(enable_thinking=False),
    )
    result = request(port, "/v1/chat/completions", data)["choices"][0]
    try:
        if result["finish_reason"] != "stop":
            return "", "invalid"
        obj = json.loads(result["message"]["content"])
        return calculate(obj), obj["op"]
    except (ValueError, KeyError, TypeError):
        return "", "invalid"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt")
    parser.add_argument("--model", default="evolution-4b")
    parser.add_argument("--ports", nargs="+", type=int, default=[18231, 18232])
    args = parser.parse_args()
    answer, op = solve(choose(args.ports, args.model), args.model, args.prompt)
    print(json.dumps(dict(answer=answer, operation=op), ensure_ascii=False))
    raise SystemExit(3 if op == "invalid" else 0)
