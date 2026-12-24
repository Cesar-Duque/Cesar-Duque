"""Jogo do README: cada voto é uma issue com o título "diff:<número>:<aprovar|rejeitar>".

O título vem de qualquer pessoa: só vale se casar inteiro com VOTO e nunca é repetido na resposta.
Teste: python scripts/jogo.py teste
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "Cesar-Duque/Cesar-Duque")
README = Path("README.md")
VOTO = re.compile(r"diff:([1-9]):(aprovar|rejeitar)")
SECAO = re.compile(r"<!-- jogo -->.*<!-- /jogo -->", re.S)

# número: (pedido, diff, decisão certa, motivo)
DIFFS = {
    1: ("O desconto de 10% passa a valer só acima de R$ 1.500.",
        "- return $total > 1000;\n+ return $total >= 1500;",
        "rejeitar",
        "O pedido diz **acima de** R$ 1.500, mas `>=` também dá desconto a quem gasta exatamente R$ 1.500."),
    2: ("Buscar o usuário pelo e-mail sem risco de injeção de SQL.",
        "- DB::select(\"SELECT * FROM users WHERE email = '$email'\");\n"
        "+ DB::select('SELECT * FROM users WHERE email = ?', [$email]);",
        "aprovar",
        "O e-mail agora vai separado da consulta, então o banco não o interpreta como SQL."),
    3: ("Mostrar os 10 pedidos de maior valor, sem alterar a lista original.",
        "- return pedidos.slice(0, 10);\n"
        "+ return pedidos.sort((a, b) => b.valor - a.valor).slice(0, 10);",
        "rejeitar",
        "`sort` reordena a própria lista `pedidos`. `toSorted` ou uma cópia antes de ordenar resolveria."),
    4: ("Listar os pedidos com o nome do cliente, sem fazer uma consulta para cada pedido.",
        "- $pedidos = Pedido::all();\n+ $pedidos = Pedido::with('cliente')->get();",
        "aprovar",
        "`with` busca todos os clientes de uma vez. Antes, cada `$pedido->cliente` faria uma nova consulta."),
    5: ("Usar o limite 10 só quando nenhum for informado. Zero é um valor válido.",
        "- const limite = filtro.limite;\n+ const limite = filtro.limite || 10;",
        "rejeitar",
        "`||` também troca o zero por 10. `??` só usa o padrão quando o valor é `null` ou `undefined`."),
    6: ("Avisar que terminou só depois que todos os e-mails forem enviados.",
        "- emails.forEach((email) => enviar(email));\n"
        "+ emails.forEach(async (email) => await enviar(email));\n  avisarFim();",
        "rejeitar",
        "`forEach` não espera as funções assíncronas, então o aviso sai antes dos envios. "
        "`await Promise.all(emails.map(enviar))` resolveria."),
    7: ("Somar os preços, que são `decimal`, sem perder precisão.",
        "- double total = itens.Sum(i => (double)i.Preco);\n+ decimal total = itens.Sum(i => i.Preco);",
        "aprovar",
        "A conversão para `double` introduzia erros em valores como 0,10. Agora a soma inteira usa `decimal`."),
    8: ("Fazer cada pedido novo começar com a própria lista de itens.",
        "- def novo_pedido(itens=[]):\n+ def novo_pedido(itens=None):\n+     itens = [] if itens is None else itens",
        "aprovar",
        "Em Python, `itens=[]` cria uma única lista, dividida entre todas as chamadas. "
        "Com `None`, cada chamada cria a sua."),
}


def link(n, voto):
    return (f"https://github.com/{REPO}/issues/new?title=diff%3A{n}%3A{voto}"
            "&body=Clique+em+Create+para+enviar+o+seu+voto.")


def desafio(n):
    pedido, diff, *_ = DIFFS[n]
    return f"**Pedido:** {pedido}\n\n```diff\n{diff}\n```"


def apurar(issues):
    """Primeiro voto de cada pessoa em cada diff: {(pessoa, diff): (número da issue, voto)}."""
    votos = {}
    for i in sorted(issues, key=lambda i: i["number"]):
        m = VOTO.fullmatch(i["title"])
        if m and int(m[1]) in DIFFS and "pull_request" not in i and i["user"]:
            votos.setdefault((i["user"]["id"], int(m[1])), (i["number"], m[2]))
    return votos


def secao(votos):
    certos = sum(voto == DIFFS[n][2] for (_, n), (_, voto) in votos.items())
    placar = (f"Votos: **{len(votos)}** · Acertos: **{round(100 * certos / len(votos))}%**" if votos
              else "Ninguém votou ainda. O primeiro voto pode ser o seu.")
    botoes = " ".join(
        f'<a href="{link(1, v).replace("&", "&amp;")}"><img src="assets/{v}.svg" height="44" alt="{v.capitalize()}"></a>'
        for v in ("aprovar", "rejeitar"))
    return (f"<!-- jogo -->\n{desafio(1)}\n\n{botoes}\n\n{placar}\n\n"
            "<sub>O botão abre uma issue pronta: clique em **Create** e a resposta chega nela em instantes. "
            "O voto é público e exige conta no GitHub.</sub>\n<!-- /jogo -->")


def resposta(issue, votos):
    m = VOTO.fullmatch(issue["title"])
    n = int(m[1])
    certo, motivo = DIFFS[n][2:]
    partes = ["### Acertou" if m[2] == certo else "### Não foi dessa vez",
              f"A melhor decisão era **{certo}**. {motivo}"]
    if votos[issue["user"]["id"], n][0] != issue["number"]:
        partes.append("Você já tinha votado neste diff, então o placar conta só o primeiro voto.")
    if n + 1 in DIFFS:
        partes.append(f"---\n\n### Próximo diff ({n + 1} de {len(DIFFS)})\n\n{desafio(n + 1)}\n\n"
                      f"[**Aprovar**]({link(n + 1, 'aprovar')}) · [**Rejeitar**]({link(n + 1, 'rejeitar')})")
    else:
        partes.append(f"Esse era o último diff. [Voltar ao perfil](https://github.com/{REPO.split('/')[0]})")
    return "\n\n".join(partes)


def api(*args):
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(r.stderr)
    return json.loads(r.stdout)


def main():
    # shortcut: relê todas as issues a cada voto; guardar o total em arquivo se passar de alguns milhares
    paginas = api("--paginate", "--slurp", f"repos/{REPO}/issues?state=all&per_page=100")
    issues = {i["number"]: i for p in paginas for i in p}
    nova = api(f"repos/{REPO}/issues/{int(os.environ['NUMERO'])}")  # a listagem pode atrasar
    issues[nova["number"]] = nova
    votos = apurar(issues.values())
    texto, trocas = SECAO.subn(lambda _: secao(votos), README.read_text(encoding="utf-8"))
    assert trocas == 1, "marcadores do jogo ausentes no README"
    README.write_text(texto, encoding="utf-8", newline="\n")
    # responde a todos os votos abertos: o GitHub descarta execuções na fila quando chegam muitos juntos
    for i in issues.values():
        m = VOTO.fullmatch(i["title"])
        if i["state"] == "open" and "pull_request" not in i and i["user"] and m and int(m[1]) in DIFFS:
            api(f"repos/{REPO}/issues/{i['number']}/comments", "-f", f"body={resposta(i, votos)}")
            api("-X", "PATCH", f"repos/{REPO}/issues/{i['number']}", "-f", "state=closed")


def teste():
    def v(num, pessoa, titulo, **extra):
        return {"number": num, "user": {"id": pessoa}, "title": titulo, "state": "open", **extra}
    issues = [v(3, 1, "diff:1:aprovar"), v(1, 1, "diff:1:rejeitar"), v(2, 2, "diff:1:aprovar"),
              v(4, 3, "diff:9:aprovar"), v(5, 3, "diff:1:rejeitar\n$(id)"), v(6, 3, "diff:1:rejeitar @todos"),
              v(7, 3, "diff:1:rejeitar", pull_request={}), {**v(8, 0, "diff:1:rejeitar"), "user": None}]
    votos = apurar(issues)
    assert votos == {(1, 1): (1, "rejeitar"), (2, 1): (2, "aprovar")}
    assert "Votos: **2** · Acertos: **50%**" in secao(votos)
    assert "Ninguém votou" in secao({})
    assert "### Acertou" in resposta(issues[1], votos) and "já tinha votado" not in resposta(issues[1], votos)
    assert "### Não foi" in resposta(issues[0], votos) and "já tinha votado" in resposta(issues[0], votos)
    assert list(DIFFS) == list(range(1, len(DIFFS) + 1)) and len(DIFFS) <= 9  # VOTO aceita um dígito
    assert all(d[2] in ("aprovar", "rejeitar") for d in DIFFS.values())
    ultimo = v(9, 4, f"diff:{len(DIFFS)}:aprovar")
    assert "último diff" in resposta(ultimo, apurar([ultimo]))
    assert len(SECAO.findall(README.read_text(encoding="utf-8"))) == 1
    print("ok")


if __name__ == "__main__":
    teste() if sys.argv[1:] == ["teste"] else main()
