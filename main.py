"""Controle de Frete"""
import json
import os
from datetime import date

from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton

NOMES = ("Janeiro Fevereiro Março Abril Maio Junho Julho Agosto "
         "Setembro Outubro Novembro Dezembro").split()
# começa em agosto de 2026 e vai até dezembro de 2060
MESES = [f"{nome} / {ano}" for ano in range(2026, 2061) for nome in NOMES
         if ano > 2026 or NOMES.index(nome) >= 7]


def mes_de_hoje():
    hoje = date.today()
    nome = f"{NOMES[hoje.month - 1]} / {hoje.year}"
    return nome if nome in MESES else MESES[0]


BRANCO = (0.945, 0.953, 0.961, 1)
VERDE = (0.063, 0.725, 0.506, 1)


class ControleFreteApp(App):
    def build(self):
        Window.clearcolor = (0.043, 0.051, 0.067, 1)
        Window.softinput_mode = "pan"
        self.mes_atual = mes_de_hoje()
        self.media_pedida = 2.0
        self.dados = {m: {"viagens": [], "diesel": [], "bordo": []}
                      for m in MESES}
        self._inputs = []
        self._carregar_dados()
        # sempre abre no mês de hoje
        self.mes_atual = self.mes_hoje = mes_de_hoje()

        raiz = BoxLayout(orientation="vertical", spacing=dp(6),
                         padding=[dp(10), dp(36), dp(10), dp(8)])
        raiz.add_widget(self._texto("Controle de Frete", 19, BRANCO, 30))
        self.spinner_mes = Spinner(text=self.mes_atual, values=self._meses_visiveis(),
                                   size_hint_y=None, height=dp(42))
        self.spinner_mes.bind(text=self.ao_mudar_mes)
        raiz.add_widget(self.spinner_mes)

        abas = BoxLayout(spacing=dp(3), size_hint_y=None, height=dp(44))
        self.paginas, self.botoes_aba = {}, {}
        for nome in ("Início", "Viagens", "Diesel", "Bordo", "Avanç.", "Mais"):
            b = self._botao(nome, lambda n=nome: self.trocar_aba(n))
            b.font_size = sp(11)
            abas.add_widget(b)
            self.botoes_aba[nome] = b
            coluna = self._coluna(spacing=dp(12))
            pagina = ScrollView(do_scroll_x=False)
            pagina.add_widget(coluna)
            self.paginas[nome] = (pagina, coluna)
        raiz.add_widget(abas)
        self.lbl_aviso = self._texto("", 12, (0.988, 0.647, 0.647, 1), 20)
        raiz.add_widget(self.lbl_aviso)
        self.area = BoxLayout()
        raiz.add_widget(self.area)

        card = self._card(self.paginas["Início"][1], "RESUMO DO MÊS")
        self.lbl_fat_valor = self._linha_resumo(card, "Total Faturado:")
        self.lbl_km_total_valor = self._linha_resumo(card, "KM Total Rodado:")
        self.lbl_km_carr_valor = self._linha_resumo(card, "KM Carregado:")
        self.lbl_km_vazio_valor = self._linha_resumo(card, "KM Vazio:")
        self.lbl_diesel_valor = self._linha_resumo(card, "Diesel Abastecido:")
        self.lbl_media_valor = self._linha_resumo(card, "Média Geral (KM/L):")


        # o formulário abre numa tela própria, acima do teclado
        self.paginas["Viagens"][1].add_widget(
            self._botao("+ Nova viagem", lambda: self.abrir_formulario(
                self.form_viagem, "Nova viagem")))
        self.form_viagem = self._coluna()
        card = self._card(self.form_viagem, "NOVA VIAGEM / TRECHO")
        self.input_rota = self._campo(card, "Rota / Descrição",
                                      "Ex: Sorriso para Paranaguá")
        tipos = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(42))
        self.btn_carr = ToggleButton(text="Carregado", group="tipo",
                                     state="down", allow_no_selection=False)
        self.btn_vazio = ToggleButton(text="Vazio", group="tipo",
                                      allow_no_selection=False)
        tipos.add_widget(self.btn_carr)
        tipos.add_widget(self.btn_vazio)
        card.add_widget(tipos)
        self.input_data_carga = self._campo(
            card, "Data do carregamento", "dd/mm", filtro_data)
        self.input_data_descarga = self._campo(
            card, "Data da descarga", "dd/mm", filtro_data)
        self.input_km_ini = self._campo(card, "KM Início", "0", "float")
        self.input_km_fim = self._campo(card, "KM Fim", "0", "float")
        self.input_fat = self._campo(card, "Faturamento (R$)", "0,00", "float")
        self._rodape_form(card, "Salvar Viagem",
                          self.salvar_viagem, "viagens")

        self.paginas["Diesel"][1].add_widget(self._botao(
            "+ Novo abastecimento", lambda: self.abrir_formulario(
                self.form_diesel, "Novo abastecimento")))
        self.form_diesel = self._coluna()
        card = self._card(self.form_diesel, "NOVO ABASTECIMENTO")
        self.input_data_diesel = self._campo(
            card, "Data do abastecimento", "dd/mm", filtro_data)
        self.input_posto = self._campo(card, "Nome do posto", "Posto")
        self.btn_completo = ToggleButton(
            text="Tanque completo? NÃO", size_hint_y=None, height=dp(42))
        self.btn_completo.bind(state=rotulo_completo)
        card.add_widget(self.btn_completo)
        self.input_diesel = self._campo(card, "Litros Abastecidos",
                                        "Ex: 450,5", "float")
        self._rodape_form(card, "Adicionar Diesel",
                          self.salvar_diesel, "diesel")

        bordo = self.paginas["Bordo"][1]
        bordo.add_widget(self._botao(
            "+ Lançar dia", lambda: self.abrir_formulario(
                self.form_bordo, "Computador de bordo")))
        self.form_bordo = self._coluna()
        card = self._card(self.form_bordo, "COMPUTADOR DE BORDO - DIA")
        self.input_data_bordo = self._campo(
            card, "Data (vazio = hoje)", "hoje", filtro_data)
        self.input_km_bordo = self._campo(
            card, "KM rodados no dia", "0", "float")
        self.input_litros_bordo = self._campo(
            card, "Litros gastos no dia", "0,0", "float")
        self._rodape_form(card, "Salvar dia", self.salvar_bordo, "bordo")

        card = self._card(bordo, "BORDO x BOMBA NO MÊS")
        self.lbls_bordo = [self._linha_resumo(card, nome) for nome in (
            "KM no bordo:", "Litros no bordo:", "Média do bordo:",
            "KM nas viagens:", "Litros na bomba:", "Média na bomba:",
            "Bomba - bordo:")]
        card = self._card(bordo, "DIAS LANÇADOS")
        self.box_bordo = self._coluna(spacing=dp(8))
        card.add_widget(self.box_bordo)

        card = self._card(self.paginas["Viagens"][1], "VIAGENS LANÇADAS")
        self.box_viagens = self._coluna(spacing=dp(8))
        card.add_widget(self.box_viagens)
        card = self._card(self.paginas["Diesel"][1],
                          "ABASTECIMENTOS LANÇADOS")
        self.box_diesel = self._coluna(spacing=dp(8))
        card.add_widget(self.box_diesel)
        self.card_mais = self._card(self.paginas["Mais"][1],
                                    "RELATÓRIO E BACKUP")

        self.corpo = self._card(self.paginas["Avanç."][1],
                                "CÁLCULO AVANÇADO DE DESEMPENHO")
        self.corpo.add_widget(self._botao(
            "Alterar média pedida", lambda: self.abrir_formulario(
                self.form_media, "Média pedida")))
        self.form_media = self._coluna(spacing=dp(8), padding=dp(10))
        self.input_media_pedida = self._campo(
            self.form_media, "Média Pedida (Base)", "2,0", "float")
        self.form_media.add_widget(self._botao(
            "Pronto", lambda: self.popup_form.dismiss()))
        self.input_media_pedida.text = str(self.media_pedida)
        self.input_media_pedida.bind(text=self.ao_alterar_media)
        self.lbls_av = [self._linha_resumo(self.corpo, r) for r in (
            "% Carregado:", "Média Meta:", "Média Real:",
            "Média Equivalente:", "Situação:")]
        self.trocar_aba("Início")
        self.atualizar_tudo()
        return raiz

    # ---------- Peças da tela ----------
    def _coluna(self, **kw):
        caixa = BoxLayout(orientation="vertical", size_hint_y=None, **kw)
        caixa.bind(minimum_height=caixa.setter("height"))
        return caixa

    def _card(self, tela, titulo):
        card = self._coluna(padding=dp(14), spacing=dp(8))
        with card.canvas.before:
            Color(0.071, 0.086, 0.118, 1)
            fundo = Rectangle()
        card.bind(pos=lambda i, v: setattr(fundo, "pos", v),
                  size=lambda i, v: setattr(fundo, "size", v))
        card.add_widget(self._criar_rotulo(titulo))
        tela.add_widget(card)
        return card

    def _texto(self, texto, tamanho, cor, altura, alinhar="center"):
        lbl = Label(text=texto, font_size=sp(tamanho), color=cor,
                    halign=alinhar, valign="middle", size_hint_y=None,
                    height=dp(altura))
        lbl.bind(size=lbl.setter("text_size"))
        return lbl

    def _criar_rotulo(self, texto):
        return self._texto(texto, 13, (0.740, 0.775, 0.825, 1), 20, "left")

    def _linha_resumo(self, caixa, nome):
        linha = BoxLayout(size_hint_y=None, height=dp(25))
        linha.add_widget(self._texto(nome, 13, (0.640, 0.680, 0.740, 1),
                                     25, "left"))
        valor = self._texto("", 13, BRANCO, 25, "right")
        linha.add_widget(valor)
        caixa.add_widget(linha)
        return valor

    def _criar_input(self, hint, input_filter=None):
        campo = TextInput(
            hint_text=hint, input_filter=input_filter, multiline=False,
            size_hint_y=None, height=dp(46), padding=[dp(12), dp(12)],
            background_color=(0.140, 0.175, 0.235, 1),
            foreground_color=(1, 1, 1, 1), cursor_color=BRANCO)
        self._inputs.append(campo)
        return campo

    def _campo(self, caixa, rotulo, hint, filtro=None):
        caixa.add_widget(self._criar_rotulo(rotulo))
        campo = self._criar_input(hint, filtro)
        caixa.add_widget(campo)
        return campo

    def _botao(self, texto, acao, cor=(0.145, 0.388, 0.922, 1)):
        b = Button(text=texto, bold=True, size_hint_y=None, height=dp(46),
                   background_normal="", background_color=cor)
        b.bind(on_release=lambda *_: (self._soltar_todos_inputs(), acao()))
        return b

    def _soltar_todos_inputs(self, *_):
        for campo in self._inputs:
            campo.focus = False
        Window.release_all_keyboards()

    def on_resume(self):
        self._soltar_todos_inputs()
        # virou o mês com o app aberto
        if self.mes_hoje != mes_de_hoje():
            self.mes_hoje = mes_de_hoje()
            self.spinner_mes.values = self._meses_visiveis()
            self.spinner_mes.text = self.mes_hoje

    def _meses_visiveis(self):
        """Até o mês que vem (ou o último com lançamento), novos primeiro."""
        ultimo = MESES.index(mes_de_hoje()) + 1
        for i, nome in enumerate(MESES):
            if any(self.dados[nome].values()):
                ultimo = max(ultimo, i)
        return MESES[:ultimo + 1][::-1]

    # ---------- Dados ----------
    def _caminho_arquivo_dados(self):
        return os.path.join(self.user_data_dir, "controle_frete_dados.json")

    def _carregar_dados(self):
        try:
            with open(self._caminho_arquivo_dados(), encoding="utf-8") as arq:
                c = json.load(arq)
            if c.get("mes_atual") in MESES:
                self.mes_atual = c["mes_atual"]
            if c.get("media_pedida") is not None:
                self.media_pedida = float(c["media_pedida"])
            for mes in MESES:
                item = c.get("meses", {}).get(mes, {})
                self.dados[mes] = {
                    "viagens": list(item.get("viagens", [])),
                    "diesel": list(item.get("diesel", [])),
                    "bordo": list(item.get("bordo", []))}
        except FileNotFoundError:
            pass
        except Exception as e:
            print("Erro ao ler os dados:", e)

    def _salvar_dados(self):
        caminho = self._caminho_arquivo_dados()
        try:
            with open(caminho + ".tmp", "w", encoding="utf-8") as arq:
                json.dump({"mes_atual": self.mes_atual,
                           "media_pedida": self.media_pedida,
                           "meses": {m: d for m, d in self.dados.items()
                                     if any(d.values())}},
                          arq, ensure_ascii=False, indent=2)
            os.replace(caminho + ".tmp", caminho)
        except Exception as e:
            self.lbl_aviso.text = f"Erro ao salvar: {e}"

    # ---------- Ações ----------
    def ao_mudar_mes(self, spinner, mes):
        self.mes_atual = mes
        self.atualizar_tudo()

    def ao_alterar_media(self, campo, texto):
        valor = ler_numero(texto)
        if valor is not None and valor >= 0:
            self.media_pedida = valor
            self.atualizar_tudo()

    # ---------- Telas de lançamento ----------
    def _rodape_form(self, card, texto, salvar, chave):
        aviso = self._texto("", 12, (0.988, 0.647, 0.647, 1), 20)
        card.add_widget(aviso)
        card.add_widget(self._botao(
            texto, lambda: self._salvar_form(salvar, aviso, chave)))
        card.add_widget(self._botao(
            "Cancelar", lambda: self.popup_form.dismiss(),
            (0.200, 0.255, 0.333, 1)))

    def abrir_formulario(self, form, titulo):
        rolagem = ScrollView(do_scroll_x=False)
        rolagem.add_widget(form)
        # ocupa só o alto da tela, sem o teclado empurrar nada
        Window.softinput_mode = ""
        self.popup_form = Popup(
            title=f"{titulo} - {self.mes_atual}", content=rolagem,
            pos_hint={"top": 0.96}, size_hint=(0.96, 0.52),
            auto_dismiss=False)

        def ao_fechar(*_):
            self._soltar_todos_inputs()
            rolagem.remove_widget(form)
            Window.softinput_mode = "pan"

        self.popup_form.bind(on_dismiss=ao_fechar)
        self.popup_form.open()

    def _salvar_form(self, salvar, aviso, chave):
        # mostra os avisos dentro da própria tela
        aviso.text = ""
        aviso_geral, self.lbl_aviso = self.lbl_aviso, aviso
        antes = len(self.dados[self.mes_atual][chave])
        try:
            salvar()
        finally:
            self.lbl_aviso = aviso_geral
        if len(self.dados[self.mes_atual][chave]) > antes:
            self.popup_form.dismiss()

    def salvar_viagem(self):
        rota = self.input_rota.text.strip()
        ini = ler_numero(self.input_km_ini.text)
        fim = ler_numero(self.input_km_fim.text)
        aberta = not self.input_km_fim.text.strip()
        if aberta:
            fim = ini
        if not rota or ini is None or fim is None:
            self.lbl_aviso.text = "Preencha a Rota e o KM Início."
            return
        if fim < ini:
            self.lbl_aviso.text = "KM Fim menor que KM Início."
            return
        carga = ler_data(self.input_data_carga.text, self.mes_atual)
        descarga = ler_data(self.input_data_descarga.text, self.mes_atual)
        if carga is None or descarga is None:
            self.lbl_aviso.text = "Data inválida. Use dd/mm."
            return
        self.dados[self.mes_atual]["viagens"].append({
            "data_carga": carga, "data_descarga": descarga,
            "rota": rota,
            "tipo": "vazio" if self.btn_vazio.state == "down"
                    else "carregado",
            "km_inicio": ini, "km_fim": fim,
            "faturamento": ler_numero(self.input_fat.text) or 0.0})
        for c in (self.input_rota, self.input_km_ini, self.input_km_fim,
                  self.input_fat, self.input_data_carga,
                  self.input_data_descarga):
            c.text = ""
        self.lbl_aviso.text = ""
        self.atualizar_tudo()

    def salvar_diesel(self):
        litros = ler_numero(self.input_diesel.text)
        if litros is None or litros <= 0:
            self.lbl_aviso.text = "Informe os litros de diesel."
            return
        data = ler_data(self.input_data_diesel.text, self.mes_atual)
        if data is None:
            self.lbl_aviso.text = "Data inválida. Use dd/mm."
            return
        self.dados[self.mes_atual]["diesel"].append({
            "litros": litros, "data": data,
            "posto": self.input_posto.text.strip(),
            "completo": self.btn_completo.state == "down"})
        self.input_diesel.text = ""
        self.input_data_diesel.text = ""
        self.input_posto.text = ""
        self.btn_completo.state = "normal"
        self.lbl_aviso.text = ""
        self.atualizar_tudo()

    def excluir_item(self, categoria, idx):
        self.dados[self.mes_atual][categoria].pop(idx)
        self.atualizar_tudo()

    def trocar_aba(self, nome):
        self.lbl_aviso.text = ""
        self.area.clear_widgets()
        self.area.add_widget(self.paginas[nome][0])
        for n, b in self.botoes_aba.items():
            b.background_color = (VERDE if n == nome
                                  else (0.200, 0.255, 0.333, 1))

    # ---------- Computador de bordo ----------
    def salvar_bordo(self):
        data = ler_data(self.input_data_bordo.text, self.mes_atual)
        if data == "":
            data = date.today().strftime("%d/%m/%Y")
        dist = ler_numero(self.input_km_bordo.text)
        litros = ler_numero(self.input_litros_bordo.text)
        if not data:
            self.lbl_aviso.text = "Informe a data. Use dd/mm."
            return
        if dist is None or dist < 0 or litros is None or litros <= 0:
            self.lbl_aviso.text = "Informe os KM e os litros do dia."
            return
        self.dados[self.mes_atual]["bordo"].append(
            {"data": data, "km": dist, "litros": litros})
        self.input_data_bordo.text = ""
        self.input_km_bordo.text = ""
        self.input_litros_bordo.text = ""
        self.lbl_aviso.text = ""
        self.atualizar_tudo()

    def _resumo_bordo(self, mes, m):
        dist = sum(float(d["km"]) for d in mes["bordo"])
        litros = sum(float(d["litros"]) for d in mes["bordo"])
        media = dist / litros if litros else 0.0
        bomba = m["total_litros"]
        dif = "-"
        if litros and bomba:
            sobra = bomba - litros
            dif = (f"{'+' if sobra > 0 else ''}{dinheiro(sobra, 1)} L "
                   f"({'+' if sobra > 0 else ''}"
                   f"{dinheiro(sobra / litros * 100, 1)}%)")
        textos = [f"{km(dist)} km", f"{dinheiro(litros, 1)} L",
                  f"{dinheiro(media)} KM/L", f"{km(m['km_total'])} km",
                  f"{dinheiro(bomba, 1)} L",
                  f"{dinheiro(m['media_real'])} KM/L", dif]
        for lbl, texto in zip(self.lbls_bordo, textos):
            lbl.text = texto

    # ---------- Cálculos ----------
    def _calcular_metricas_mes(self, mes):
        fat = carr = vazio = 0.0
        for v in mes["viagens"]:
            dist = max(0.0, float(v.get("km_fim", 0))
                       - float(v.get("km_inicio", 0)))
            fat += float(v.get("faturamento", 0))
            if v.get("tipo") == "vazio":
                vazio += dist
            else:
                carr += dist
        litros = sum(float(d.get("litros", 0)) for d in mes["diesel"])
        total = carr + vazio
        real = total / litros if litros > 0 else 0.0
        porc = carr / total * 100 if total > 0 else 0.0
        base = self.media_pedida
        meta = base - (porc - 50) * 0.014 if total > 0 else base
        equiv, status = base, "Aguardando diesel"
        if litros > 0 and meta > 0:
            equiv = base * real / meta
            dif = equiv - base
            onde = "ACIMA" if real >= meta else "ABAIXO"
            status = (f"{onde} DA META "
                      f"({'+' if dif >= 0 else ''}{dinheiro(dif)})")
        return {"fat_total": fat, "km_total": total, "km_carr": carr,
                "km_vazio": vazio, "total_litros": litros,
                "media_real": real, "porc_carr": porc, "media_meta": meta,
                "media_equiv": equiv, "status_texto": status}

    def atualizar_tudo(self):
        mes = self.dados[self.mes_atual]
        m = self._calcular_metricas_mes(mes)
        self.lbl_media_valor.text = f"{dinheiro(m['media_real'])} KM/L"
        valores = [f"{dinheiro(m['porc_carr'], 1)}%",
                   dinheiro(m["media_meta"]), dinheiro(m["media_real"]),
                   dinheiro(m["media_equiv"]), m["status_texto"]]
        for lbl, texto in zip(self.lbls_av, valores):
            lbl.text = texto
        self._construir_historico(mes)
        self._sugerir_km()
        self._resumo_bordo(mes, m)
        self._salvar_dados()

    def _sugerir_km(self):
        """KM Início = KM Fim da última viagem (do mês ou anteriores)."""
        sugestao = ""
        for nome in reversed(MESES[:MESES.index(self.mes_atual) + 1]):
            viagens = self.dados[nome]["viagens"]
            if viagens:
                if not aberta(viagens[-1]):
                    sugestao = km(viagens[-1]["km_fim"])
                break
        # não apaga o que foi digitado à mão
        if self.input_km_ini.text in ("", getattr(self, "_km_sugerido", "")):
            self.input_km_ini.text = sugestao
        self._km_sugerido = sugestao

    def _construir_historico(self, mes):
        for caixa, chave in ((self.box_viagens, "viagens"),
                             (self.box_diesel, "diesel"),
                             (self.box_bordo, "bordo")):
            caixa.clear_widgets()
            if not mes[chave]:
                caixa.add_widget(self._texto(
                    "Nenhum lançamento neste mês.", 13, BRANCO, 30))


"""Melhorias do Controle de Frete. Fica na mesma pasta do main.py."""
import json
import os
import re
import shutil
import sys

from kivy.core.clipboard import Clipboard
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

AZUL = (0.145, 0.388, 0.922, 1)
VERMELHO = (0.860, 0.240, 0.240, 1)
CINZA = (0.200, 0.255, 0.333, 1)


def ler_numero(texto):
    """Lê no padrão brasileiro: 54.300 = 54300 e 54.300,50 = 54300.5"""
    t = (texto or "").strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def dinheiro(valor, decimais=2):
    texto = f"{valor:,.{decimais}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def km(valor):
    return dinheiro(float(valor), 0)


def filtro_numero(texto, from_undo):
    return "".join(c for c in texto if c in "0123456789.,")


def botao(texto, cor, acao):
    b = Button(text=texto, bold=True, font_size=sp(13), size_hint_y=None,
               height=dp(44), background_normal="", background_color=cor)
    b.bind(on_release=lambda *_: acao())
    return b


def aberta(viagem):
    """Viagem sem KM final (ou final igual ao inicial)."""
    return float(viagem.get("km_fim", 0)) <= float(viagem.get("km_inicio", 0))


def filtro_data(texto, from_undo):
    return "".join(c for c in texto if c in "0123456789/")


def ler_data(texto, mes_atual):
    """Aceita 5/12, 0512 ou 05/12/2026. Vazio é permitido."""
    t = (texto or "").strip()
    if not t:
        return ""
    if "/" in t:
        partes = t.split("/")
    else:
        partes = [t[:2], t[2:4], t[4:]] if len(t) in (4, 6, 8) else []
    partes = [x for x in partes if x]
    try:
        dia, mes = int(partes[0]), int(partes[1])
        if len(partes) > 2:
            ano = int(partes[2])
        else:
            ano = int(mes_atual.split()[-1])
            # ex.: carregou em dezembro e lançou em janeiro
            if mes == 12 and mes_atual.startswith("Janeiro"):
                ano -= 1
        if ano < 100:
            ano += 2000
        return date(ano, mes, dia).strftime("%d/%m/%Y")
    except (ValueError, IndexError):
        return None


def rotulo_completo(botao_, estado):
    botao_.text = "Tanque completo? " + ("SIM" if estado == "down" else "NÃO")


def criar_pdf(linhas):
    """PDF simples (A4) a partir de uma lista de (texto, negrito)."""
    paginas = [linhas[i:i + 50] for i in range(0, len(linhas), 50)]
    objetos = ["<< /Type /Catalog /Pages 2 0 R >>", ""]
    for fonte in ("Helvetica", "Helvetica-Bold"):
        objetos.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{fonte} "
                       "/Encoding /WinAnsiEncoding >>")
    filhos = []
    for pagina in paginas:
        cmds = []
        for n, (texto, negrito) in enumerate(pagina):
            for antes in ("\\", "(", ")"):
                texto = texto.replace(antes, "\\" + antes)
            fonte = "F2 12" if negrito else "F1 11"
            cmds.append(f"BT /{fonte} Tf 40 {800 - n * 15} Td "
                        f"({texto}) Tj ET")
        corpo = "\n".join(cmds).encode("cp1252", "replace").decode("cp1252")
        num = len(objetos) + 1
        filhos.append(f"{num} 0 R")
        objetos.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                       f"/Contents {num + 1} 0 R >>")
        objetos.append(f"<< /Length {len(corpo)} >>\nstream\n{corpo}"
                       "\nendstream")
    objetos[1] = (f"<< /Type /Pages /Kids [{' '.join(filhos)}] "
                  f"/Count {len(filhos)} >>")
    pdf = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for n, obj in enumerate(objetos, 1):
        posicoes.append(len(pdf))
        pdf += f"{n} 0 obj\n{obj}\nendobj\n".encode("cp1252", "replace")
    inicio = len(pdf)
    pdf += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    for pos in posicoes:
        pdf += f"{pos:010d} 00000 n \n".encode()
    pdf += (f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
            f"startxref\n{inicio}\n%%EOF").encode()
    return bytes(pdf)


def linhas_relatorio(mes_nome, dados, m):
    total = m["km_total"]
    p_carr = m["km_carr"] / total * 100 if total else 0.0
    p_vazio = 100 - p_carr if total else 0.0
    linhas = [
        (f"Controle de Frete - {mes_nome}", True), ("", False),
        ("RESUMO DO MÊS", True),
        (f"Total faturado: R$ {dinheiro(m['fat_total'])}", False),
        (f"KM total: {km(total)} km", False),
        (f"KM carregado: {km(m['km_carr'])} km "
         f"({dinheiro(p_carr, 1)}%)", False),
        (f"KM vazio: {km(m['km_vazio'])} km "
         f"({dinheiro(p_vazio, 1)}%)", False),
        (f"Diesel abastecido: {dinheiro(m['total_litros'])} L", False),
        (f"Média: {dinheiro(m['media_real'])} km/l", False),
        ("", False), (f"VIAGENS ({len(dados['viagens'])})", True)]
    for n, v in enumerate(dados["viagens"], 1):
        dist = max(0.0, float(v.get("km_fim", 0))
                   - float(v.get("km_inicio", 0)))
        linhas += [
            (f"{n}. {v.get('rota', '')[:75]}", True),
            (f"Carga: {v.get('data_carga') or '-'}    "
             f"Descarga: {v.get('data_descarga') or '-'}    "
             f"{v.get('tipo', '')}", False),
            ((f"KM {km(v.get('km_inicio', 0))} - EM ABERTO" if aberta(v)
              else f"KM {km(v.get('km_inicio', 0))} a "
                   f"{km(v.get('km_fim', 0))} = {km(dist)} km")
             + f"    Valor: R$ "
             f"{dinheiro(float(v.get('faturamento', 0)))}", False),
            ("", False)]
    return linhas


def iniciar(Base):
    principal = sys.modules[Base.__module__]
    principal._parse_numero = ler_numero
    principal._fmt_virgula = dinheiro

    class App(Base):
        def build(self):
            raiz = super().build()

            card = self.card_mais
            card.add_widget(botao("Gerar PDF do mês", AZUL, self.gerar_pdf))
            card.add_widget(botao("Enviar backup (WhatsApp)", CINZA,
                                  self.enviar_backup))
            card.add_widget(botao("Restaurar backup copiado", CINZA,
                                  self.pedir_restauracao))
            return raiz

        def _criar_input(self, hint, input_filter=None):
            if input_filter == "float":
                input_filter = filtro_numero
            return super()._criar_input(hint, input_filter)

        def atualizar_tudo(self):
            super().atualizar_tudo()
            m = self._calcular_metricas_mes(self.dados[self.mes_atual])
            self.lbl_fat_valor.text = f"R$ {dinheiro(m['fat_total'])}"
            self.lbl_km_total_valor.text = f"{km(m['km_total'])} km"
            self.lbl_km_carr_valor.text = f"{km(m['km_carr'])} km"
            self.lbl_km_vazio_valor.text = f"{km(m['km_vazio'])} km"
            self.lbl_diesel_valor.text = f"{dinheiro(m['total_litros'])} L"

        # ---------- Lista ----------
        def _linha(self, caixa, texto, cor, editar, excluir,
                   nome="Editar"):
            linha = BoxLayout(orientation="vertical", spacing=dp(4),
                              size_hint_y=None, height=dp(112))
            info = Label(text=texto, font_size=sp(12), color=cor,
                         halign="left", valign="middle", shorten=False)
            info.bind(size=info.setter("text_size"))
            botoes = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(44))
            botoes.add_widget(botao(nome, AZUL, editar))
            botoes.add_widget(botao("Excluir", VERMELHO, excluir))
            linha.add_widget(info)
            linha.add_widget(botoes)
            caixa.add_widget(linha)

        def _construir_historico(self, mes_data):
            super()._construir_historico(mes_data)
            viagens, diesel = mes_data["viagens"], mes_data["diesel"]
            for i, v in enumerate(viagens):
                dist = max(0.0, float(v.get("km_fim", 0))
                           - float(v.get("km_inicio", 0)))
                self._linha(
                    self.box_viagens,
                    f"{v.get('rota', '')}\n"
                    f"Carga: {v.get('data_carga') or '-'}  "
                    f"Descarga: {v.get('data_descarga') or '-'}\n"
                    f"{v.get('tipo', '')} | "
                    f"{'EM ABERTO' if aberta(v) else km(dist) + ' km'} | "
                    f"R$ {dinheiro(float(v.get('faturamento', 0)))}",
                    (0.560, 0.820, 0.980, 1),
                    lambda i=i: self.iniciar_edicao(i),
                    lambda i=i: self.excluir_item("viagens", i),
                    "Finalizar" if aberta(v) else "Editar")
            for i, d in enumerate(diesel):
                cheio = {True: "Completo", False: "Parcial"}.get(
                    d.get("completo"), "-")
                self._linha(
                    self.box_diesel,
                    f"{d.get('data') or '-'}  {d.get('posto', '')}\n"
                    f"{dinheiro(float(d.get('litros', 0)))} L | {cheio}",
                    (0.961, 0.620, 0.043, 1),
                    lambda i=i: self.editar_diesel(i),
                    lambda i=i: self.excluir_item("diesel", i))

            for i, d in enumerate(mes_data["bordo"]):
                self._linha(
                    self.box_bordo,
                    f"{d.get('data', '-')}\n{km(d['km'])} km | "
                    f"{dinheiro(float(d['litros']), 1)} L | "
                    f"{dinheiro(float(d['km']) / float(d['litros']))} KM/L",
                    (0.700, 0.900, 0.700, 1),
                    lambda i=i: self.editar_bordo(i),
                    lambda i=i: self.excluir_item("bordo", i))

        def editar_bordo(self, idx):
            d = self.dados[self.mes_atual]["bordo"][idx]

            def salvar(novos):
                data = ler_data(novos[0], self.mes_atual)
                dist = ler_numero(novos[1])
                litros = ler_numero(novos[2])
                if not data or dist is None or litros is None or litros <= 0:
                    return "Confira os campos."
                d.update(data=data, km=dist, litros=litros)

            self._tela_editar("Editar dia", [
                ("Data", d.get("data", ""), filtro_data),
                ("KM rodados", km(d["km"]), "float"),
                ("Litros", dinheiro(float(d["litros"]), 1), "float")], salvar)

        # ---------- Tela de editar ----------
        def _tela_editar(self, titulo, campos, ao_salvar, extra=None):
            caixa = self._coluna(spacing=dp(5), padding=dp(10))
            rolagem = ScrollView(do_scroll_x=False)
            rolagem.add_widget(caixa)
            entradas = []
            for rotulo, valor, filtro in campos:
                caixa.add_widget(self._criar_rotulo(rotulo))
                c = self._criar_input("", filtro)
                c.text = valor
                caixa.add_widget(c)
                entradas.append(c)
            aviso = self._criar_rotulo("")
            caixa.add_widget(aviso)
            # ocupa só o alto da tela, acima do teclado, sem empurrar nada
            Window.softinput_mode = ""
            tela = Popup(title=titulo, content=rolagem,
                         pos_hint={"top": 0.96}, size_hint=(0.96, 0.52),
                         auto_dismiss=False)

            def fechar(*_):
                self._soltar_todos_inputs(0.2)
                for c in entradas:
                    self._inputs.remove(c)
                tela.dismiss()
                Window.softinput_mode = "pan"

            def salvar():
                erro = ao_salvar([c.text.strip() for c in entradas])
                if erro:
                    aviso.text = erro
                    return
                fechar()
                self.atualizar_tudo()

            if extra:
                caixa.add_widget(extra)
            caixa.add_widget(botao("Salvar alteração", AZUL, salvar))
            caixa.add_widget(botao("Cancelar", CINZA, fechar))
            tela.open()

        def iniciar_edicao(self, idx):
            v = self.dados[self.mes_atual]["viagens"][idx]
            antes = [v.get("rota", ""), km(v.get("km_inicio", 0)),
                     "" if aberta(v) else km(v.get("km_fim", 0)),
                     dinheiro(float(v.get("faturamento", 0))),
                     v.get("data_carga", ""), v.get("data_descarga", "")]
            chaves = ["rota", "km_inicio", "km_fim", "faturamento",
                      "data_carga", "data_descarga"]

            def salvar(novos):
                item = dict(v)
                # só troca o que você realmente mudou
                for chave, velho, novo in zip(chaves, antes, novos):
                    if novo == velho:
                        continue
                    if chave == "km_fim" and not novo:
                        valor = item["km_inicio"]
                    elif chave.startswith("data_"):
                        valor = ler_data(novo, self.mes_atual)
                    elif chave == "rota":
                        valor = novo or None
                    else:
                        valor = ler_numero(novo)
                    if valor is None:
                        return "Confira os campos."
                    item[chave] = valor
                if aberta(v) and not novos[2]:
                    item["km_fim"] = item["km_inicio"]
                if item["km_fim"] < item["km_inicio"]:
                    return "KM Fim menor que KM Início."
                v.update(item)

            rotulos = ["Rota", "KM Início", "KM Fim", "Faturamento (R$)",
                       "Data do carregamento", "Data da descarga"]
            filtros = [None, "float", "float", "float",
                       filtro_data, filtro_data]
            campos = list(zip(rotulos, antes, filtros))
            # tipo (carregado/vazio) se troca excluindo e lançando de novo
            self._tela_editar("Editar viagem", campos, salvar)

        def editar_diesel(self, idx):
            d = self.dados[self.mes_atual]["diesel"][idx]
            cheio = ToggleButton(size_hint_y=None, height=dp(42))
            cheio.bind(state=rotulo_completo)
            cheio.state = "down" if d.get("completo") else "normal"
            rotulo_completo(cheio, cheio.state)

            def salvar(novos):
                litros = ler_numero(novos[0])
                data = ler_data(novos[1], self.mes_atual)
                if litros is None or litros <= 0:
                    return "Informe os litros."
                if data is None:
                    return "Data inválida. Use dd/mm."
                d.update(litros=litros, data=data, posto=novos[2],
                         completo=cheio.state == "down")

            self._tela_editar("Editar abastecimento", [
                ("Litros", dinheiro(float(d.get("litros", 0))), "float"),
                ("Data", d.get("data", ""), filtro_data),
                ("Posto", d.get("posto", ""), None)], salvar, cheio)

        # ---------- PDF ----------
        def gerar_pdf(self):
            mes = self.dados[self.mes_atual]
            pdf = criar_pdf(linhas_relatorio(
                self.mes_atual, mes, self._calcular_metricas_mes(mes)))
            nome = "frete_" + self.mes_atual.replace(" / ", "_") + ".pdf"
            try:
                if platform == "android":
                    self._pdf_downloads(nome, pdf)
                    onde = "na pasta Downloads"
                else:
                    caminho = os.path.join(self.user_data_dir, nome)
                    with open(caminho, "wb") as arq:
                        arq.write(pdf)
                    onde = "em " + caminho
                self._avisar(f"PDF salvo {onde}:\n{nome}", titulo="Relatório")
            except Exception as e:
                self._avisar(f"Não consegui gerar o PDF:\n{e}",
                             titulo="Relatório")

        def _pdf_downloads(self, nome, pdf):
            from jnius import autoclass
            if autoclass("android.os.Build$VERSION").SDK_INT < 29:
                raise RuntimeError("Precisa de Android 10 ou mais novo")
            resolver = autoclass(
                "org.kivy.android.PythonActivity").mActivity.getContentResolver()
            valores = autoclass("android.content.ContentValues")()
            valores.put("_display_name", nome)
            valores.put("mime_type", "application/pdf")
            downloads = autoclass("android.provider.MediaStore$Downloads")
            uri = resolver.insert(downloads.EXTERNAL_CONTENT_URI, valores)
            pfd = resolver.openFileDescriptor(uri, "w")
            with os.fdopen(pfd.detachFd(), "wb") as destino:
                destino.write(pdf)

        # ---------- Backup ----------
        def _carregar_dados(self):
            caminho = self._caminho_arquivo_dados()
            if os.path.exists(caminho):
                try:
                    with open(caminho, encoding="utf-8") as arq:
                        json.load(arq)
                except Exception:
                    shutil.copy(caminho, caminho + ".corrompido")
            super()._carregar_dados()

        def _salvar_dados(self):
            super()._salvar_dados()
            tem_dados = any(m["viagens"] or m["diesel"] or m.get("bordo")
                            for m in self.dados.values())
            if platform != "android" or not tem_dados:
                return
            try:
                self._backup_downloads()
            except Exception as e:
                self.lbl_aviso.text = f"Backup falhou: {e}"[:60]

        def _backup_downloads(self):
            from jnius import autoclass
            if autoclass("android.os.Build$VERSION").SDK_INT < 29:
                return
            resolver = autoclass(
                "org.kivy.android.PythonActivity").mActivity.getContentResolver()
            Uri = autoclass("android.net.Uri")
            guardado = os.path.join(self.user_data_dir, "backup_uri.txt")
            pfd = None
            if os.path.exists(guardado):
                try:
                    with open(guardado) as arq:
                        uri = Uri.parse(arq.read())
                    pfd = resolver.openFileDescriptor(uri, "wt")
                except Exception:
                    pfd = None
            if pfd is None:
                valores = autoclass("android.content.ContentValues")()
                valores.put("_display_name", "controle_frete_backup.json")
                valores.put("mime_type", "application/json")
                downloads = autoclass("android.provider.MediaStore$Downloads")
                uri = resolver.insert(downloads.EXTERNAL_CONTENT_URI, valores)
                with open(guardado, "w") as arq:
                    arq.write(uri.toString())
                pfd = resolver.openFileDescriptor(uri, "wt")
            with open(self._caminho_arquivo_dados(), "rb") as origem:
                conteudo = origem.read()
            with os.fdopen(pfd.detachFd(), "wb") as destino:
                destino.write(conteudo)

        def enviar_backup(self):
            with open(self._caminho_arquivo_dados(), encoding="utf-8") as arq:
                texto = json.dumps(json.load(arq), ensure_ascii=False,
                                   separators=(",", ":"))
            if platform != "android":
                Clipboard.copy(texto)
                return
            try:
                from jnius import autoclass, cast
                Intent = autoclass("android.content.Intent")
                String = autoclass("java.lang.String")
                intent = Intent(Intent.ACTION_SEND)
                intent.setType("text/plain")
                intent.putExtra(Intent.EXTRA_TEXT,
                                cast("java.lang.CharSequence", String(texto)))
                escolha = Intent.createChooser(
                    intent, cast("java.lang.CharSequence",
                                 String("Enviar backup")))
                autoclass("org.kivy.android.PythonActivity"
                          ).mActivity.startActivity(escolha)
            except Exception as e:
                self._avisar(f"Não consegui enviar:\n{e}")

        def _ler_area_transferencia(self):
            if platform != "android":
                return Clipboard.paste()
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            clip = activity.getSystemService("clipboard").getPrimaryClip()
            return str(clip.getItemAt(0).coerceToText(activity).toString())

        def _avisar(self, texto, acao=None, titulo="Backup"):
            caixa = BoxLayout(orientation="vertical", spacing=dp(10),
                              padding=dp(12))
            lbl = Label(text=texto, halign="center", valign="middle")
            lbl.bind(size=lbl.setter("text_size"))
            caixa.add_widget(lbl)
            tela = Popup(title=titulo, content=caixa, size_hint=(0.9, 0.5))

            def confirmar():
                tela.dismiss()
                acao()

            if acao:
                caixa.add_widget(botao("Sim, substituir", VERMELHO, confirmar))
            caixa.add_widget(botao("Fechar", CINZA, tela.dismiss))
            tela.open()

        def pedir_restauracao(self):
            try:
                novo = json.loads(self._ler_area_transferencia())
                assert isinstance(novo["meses"], dict)
            except Exception:
                self._avisar("Copie antes o texto completo do backup.")
                return
            total = sum(len(m.get("viagens", []))
                        for m in novo["meses"].values())
            self._avisar(f"O backup tem {total} viagens.\nSubstituir os dados "
                         "atuais?", lambda: self._restaurar(novo))

        def _restaurar(self, novo):
            caminho = self._caminho_arquivo_dados()
            shutil.copy(caminho, caminho + ".antes")
            with open(caminho, "w", encoding="utf-8") as arq:
                json.dump(novo, arq, ensure_ascii=False)
            self._carregar_dados()
            self.spinner_mes.text = self.mes_atual
            self.input_media_pedida.text = str(self.media_pedida)
            self.atualizar_tudo()

    # mantém o mesmo nome, para usar os mesmos dados de antes
    App.__name__ = Base.__name__
    App().run()


if __name__ == "__main__":
    iniciar(ControleFreteApp)
