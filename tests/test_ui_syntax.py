"""Trava de regressao para o JS da interface.

Motivo: um `}` sobrando no app.js gerou `SyntaxError` no parse e matou o
script inteiro — nenhum botão funcionava. Este teste faz análise estática
(balanceamento de delimitadores) e falharia naquele caso, além de exigir
que o boot isolado cubra todos os inits.
"""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "ui" / "js" / "app.js"
MAPA_JS = ROOT / "ui" / "js" / "mapa.js"
MAPA_GUIA_JS = ROOT / "ui" / "js" / "mapa-guia.js"
INDEX_HTML = ROOT / "ui" / "index.html"


def skip_regex(src: str, i: int, n: int) -> int:
    """Pula um literal /.../flags a partir da barra em i; retorna índice final."""
    i += 1
    in_class = False
    while i < n:
        c = src[i]
        if c == "\n":
            break
        if c == "\\":
            i += 2
            continue
        if c == "[":
            in_class = True
        elif c == "]":
            in_class = False
        elif c == "/" and not in_class:
            i += 1
            while i < n and src[i] in "gimsuvy":
                i += 1
            break
        i += 1
    return i


def check_delimiters(src: str) -> str | None:
    """Retorna descrição do erro ou None se {}()[] estão balanceados."""
    pairs = {"}": "{", ")": "(", "]": "["}
    stack: list[tuple[str, int]] = []
    tpl_depths: list[int] = []  # profundidade de {} ao abrir cada template
    state = "code"
    line = 1
    i, n = 0, len(src)
    round_depth = 0
    prev_sig = ""  # último caractere significativo (p/ detectar regex)
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "\n":
            line += 1
            if state == "line":
                state = "code"
            i += 1
            continue
        if state == "line":
            i += 1
            continue
        if state == "block":
            if c == "*" and nxt == "/":
                state = "code"
                i += 1
            i += 1
            continue
        if state in ("sq", "dq"):
            if c == "\\":
                i += 2
                continue
            if (state == "sq" and c == "'") or (state == "dq" and c == '"'):
                state = "code"
            i += 1
            continue
        if state == "tpl":
            if c == "\\":
                i += 2
                continue
            if c == "`" and round_depth == tpl_depths[-1]:
                tpl_depths.pop()
                state = "code"
                i += 1
                continue
            # dentro de template, chaves contam normalmente
        else:  # code
            if c == "/" and nxt == "/":
                state = "line"
                i += 2
                continue
            if c == "/" and nxt == "*":
                state = "block"
                i += 2
                continue
            if c == "/" and nxt not in ("/", "*", "="):
                # Heurística regex-vs-divisão: regex vem após
                # início de expressão; divisão após valor/fechamento.
                if prev_sig in ("", "=", "(", ",", ":", "[", "{", ";",
                                "!", "&", "|", "?", "+", "-", "*", "%",
                                "<", ">", "^", "~", "\n"):
                    i = skip_regex(src, i, n)
                    prev_sig = "/"
                    continue
            if c == "'":
                state = "sq"
                i += 1
                continue
            if c == '"':
                state = "dq"
                i += 1
                continue
            if c == "`":
                tpl_depths.append(round_depth)
                state = "tpl"
                i += 1
                continue
            if not c.isspace():
                prev_sig = c
        if c in "{([":
            stack.append((c, line))
            if c == "{":
                round_depth += 1
        elif c in "})]":
            if c == "}":
                round_depth -= 1
            if not stack:
                return f"fechamento '{c}' sem abertura (linha {line})"
            opener, opened_line = stack.pop()
            if opener != pairs[c]:
                return (
                    f"fechamento '{c}' na linha {line} não casa com "
                    f"'{opener}' da linha {opened_line}"
                )
        i += 1
    if state != "code":
        return f"fim de arquivo dentro de {state} (string/comentário não fechado)"
    if stack:
        opener, opened_line = stack[-1]
        return f"abertura '{opener}' da linha {opened_line} nunca foi fechada"
    return None


class UiSyntaxTests(unittest.TestCase):
    def test_app_js_balanceado(self):
        src = APP_JS.read_text(encoding="utf-8")
        self.assertGreater(len(src), 10000)  # garante que leu o arquivo real
        error = check_delimiters(src)
        self.assertIsNone(error, f"JS com erro de sintaxe: {error}")

    def test_boot_isolado_cobre_todos_os_inits(self):
        src = APP_JS.read_text(encoding="utf-8")
        inits = re.findall(r'\["([\w-]+)",\s*(\w+)\]', src)
        self.assertGreaterEqual(len(inits), 8)
        # O init pode estar em qualquer script que o index.html carrega na abertura.
        scripts = re.findall(r'<script src="(js/[\w.-]+)"', INDEX_HTML.read_text(encoding="utf-8"))
        boot_src = "\n".join((APP_JS.parent.parent / s).read_text(encoding="utf-8") for s in scripts)
        for _, fn in inits:
            self.assertRegex(boot_src, rf"function {fn}\(",
                             f"init '{fn}' listado no boot mas sem definição")

    def test_mapa_js_balanceado(self):
        src = MAPA_JS.read_text(encoding="utf-8")
        self.assertIn("AtlasMapa", src)
        error = check_delimiters(src)
        self.assertIsNone(error, f"mapa.js com erro de sintaxe: {error}")

    def test_mapa_guia_js_balanceado(self):
        src = MAPA_GUIA_JS.read_text(encoding="utf-8")
        self.assertIn('TEMPLATES["guia-completo"]', src)
        self.assertIn("Material informativo. Não substitui simulação, análise de crédito ou as condições oficiais da CAIXA.", src)
        error = check_delimiters(src)
        self.assertIsNone(error, f"mapa-guia.js com erro de sintaxe: {error}")
        self.assertIn("js/mapa-guia.js", MAPA_JS.read_text(encoding="utf-8"))
        self.assertNotIn("mapa-guia.js", INDEX_HTML.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_datas_e_leitor(self):
        """Datas dd/mm/aaaa <-> ISO e texto corrido do leitor sem a sobreposição dos trechos."""
        ui = APP_JS.parent
        script = (
            "globalThis.HTMLInputElement = class {}; globalThis.window = globalThis;"
            "globalThis.document = { addEventListener() {} };"
            f"eval(require('fs').readFileSync({json.dumps(str(ui / 'datepicker.js'))}, 'utf8'));"
            f"eval(require('fs').readFileSync({json.dumps(str(ui / 'biblioteca.js'))}, 'utf8').replace('\"use strict\";', ''));"
            "const D = window.AtlasDate;"
            "const a = 'Primeira parte do texto do normativo com a regra principal e o fim do trecho um.';"
            "const b = a.slice(-45) + ' Continua no trecho dois sem repetir nada.';"
            "const blocks = buildBlocks([{page_number: 1, section_title: 'Item 1', content: a},"
            " {page_number: 1, section_title: 'Item 1', content: b}]);"
            "process.stdout.write(JSON.stringify({br: D.isoToBr('2026-12-20'), iso: D.brToIso('20/12/2026'),"
            " bad: D.brToIso('31/02/2026'), mask: D.maskBr('20122026'), part: D.maskBr('201'),"
            " text: blocks.filter(x => x.type === 'p').map(x => x.text).join(' '), titles: blocks.filter(x => x.type === 'title').length}));"
        )
        out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True,
                                        encoding="utf-8", check=True).stdout)
        self.assertEqual(out["br"], "20/12/2026")
        self.assertEqual(out["iso"], "2026-12-20")
        self.assertEqual(out["bad"], "")
        self.assertEqual(out["mask"], "20/12/2026")
        self.assertEqual(out["part"], "20/1")
        self.assertEqual(out["text"].count("fim do trecho um."), 1)
        self.assertIn("Continua no trecho dois", out["text"])
        self.assertEqual(out["titles"], 1)

    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_mascara_de_dinheiro(self):
        """O texto mascarado é sempre aceito por parseMoneyInput."""
        cases = {"2100000": "2.100.000", "210.0000": "2.100.000", "3200,015": "3.200,01",
                 "R$ 1.500,5": "1.500,5", "210000.50": "210.000,50", ",5": "0,5", "007": "7", "": ""}
        script = (
            "const window = globalThis; window.window = window;"
            f"eval(require('fs').readFileSync({json.dumps(str(MAPA_JS))}, 'utf8'));"
            "const U = window.AtlasMapa._util; const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            "process.stdout.write(JSON.stringify(Object.keys(cases).map(k => [k, U.maskMoney(k), U.parseMoneyInput(U.maskMoney(k))])));"
        )
        out = json.loads(subprocess.run(["node", "-e", script], input=json.dumps(cases), capture_output=True,
                                        text=True, encoding="utf-8", check=True).stdout)
        for raw, masked, cents in out:
            self.assertEqual(masked, cases[raw], raw)
            if masked:
                self.assertIsNotNone(cents, masked)

    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_mapa_guia_render_respeita_status(self):
        """Renderiza o guia (DOM mínimo) com o snapshot real do seed."""
        import sys
        sys.path.insert(0, str(ROOT))
        from mapa import engine
        from mapa.store import MapaStore

        with tempfile.TemporaryDirectory() as tmp:
            rs = MapaStore(Path(tmp) / "a.sqlite").active()["payload"]
            snap = engine.resolve_snapshot(rs, "demais", "D4", None)
            snap["updated_at"] = "2026-12-17T10:00:00"
            script = (
                "const window = globalThis; window.window = window;"
                "globalThis.document = { createElement: () => ({ setAttribute() {}, innerHTML: '' }) };"
                f"eval(require('fs').readFileSync({json.dumps(str(MAPA_JS))}, 'utf8'));"
                f"eval(require('fs').readFileSync({json.dumps(str(MAPA_GUIA_JS))}, 'utf8'));"
                "const snap = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                "const el = window.AtlasMapa.templates['guia-completo'].render(snap, "
                "{ region: 'nne', title: '<b>x</b>' }, {});"
                "process.stdout.write(el.innerHTML);"
            )
            html = subprocess.run(["node", "-e", script], input=json.dumps(snap), capture_output=True,
                                  text=True, encoding="utf-8", check=True).stdout
        rows = re.findall(r"<tr.*?</tr>", html)
        f31 = next(r for r in rows if "5.000,01 a" in r)
        reduced = re.search(r'gs-rate-reduced">(.*?)</td>', f31).group(1)
        self.assertIn("7,00%", reduced)
        # Desconto cotista confirmado (seed v4): a taxa reduzida herda só o "aguardando" da taxa normal.
        self.assertNotIn('class="gs-mark"', reduced)
        self.assertIn('class="gs-wait"', reduced)
        sbpe = next(r for r in rows if ">SBPE<" in r)
        limite = re.sub(r"<[^>]+>", "", re.search(r'gs-limit">(.*?)</td>', sbpe).group(1))
        self.assertIn("SFH até R$ 2,25 mi", limite)
        self.assertIn("acima: SFI (sem limite)", limite)
        self.assertNotIn("a confirmar", limite)
        bloco = re.sub(r"<[^>]+>", "", html.split("SBPE · SFH e SFI", 1)[1].split("</section>")[0].split("</div>")[0])
        for trecho in ("12%", "35 anos", "30%", "80%", "FGTS"):
            self.assertIn(trecho, bloco)
        self.assertIn("Taxas para Sul, Sudeste e Centro-Oeste", html)  # região do snapshot, não das opções
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)
        self.assertIn("Material informativo. Não substitui simulação, análise de crédito ou as condições oficiais da CAIXA.", html)

    def test_mapa_nao_carrega_no_boot(self):
        html = INDEX_HTML.read_text(encoding="utf-8")
        self.assertNotIn("mapa.js", html)
        self.assertNotIn("mapa.css", html)
        self.assertIn('id="mapa-root"', html)
        self.assertIn("function loadMapaModule(", APP_JS.read_text(encoding="utf-8"))

    def test_mapa_consulta_em_etapas_e_configuracoes(self):
        html = INDEX_HTML.read_text(encoding="utf-8")
        for needle in ('id="btn-mapa-mode-steps"', 'id="btn-mapa-mode-single"', 'id="opt-mapa-preview"',
                       'data-mapa-go="new"', 'data-mapa-go="tabelas"'):
            self.assertIn(needle, html)
        src = MAPA_JS.read_text(encoding="utf-8")
        self.assertIn('["tabelas", "Tabelas"]', src)
        for needle in ("atlas-mapa-mode", "atlas-mapa-preview", "atlas-mapa-settings", 'role="radiogroup"',
                       'setAttribute("aria-current", "step")', "owns_nearby_property: state.owns"):
            self.assertIn(needle, src)
        self.assertIn("function initSettingsMapa(", APP_JS.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
