"""ED-PRINT - Melhorador de Imagens (janela)."""
import os
import queue
import threading
import time
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

BASE = Path(__file__).resolve().parent
VERMELHO = "#EE2B1F"
VERMELHO_ESCURO = "#C41E14"
CINZA = "#F4F4F4"
EXTENSOES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("ED-PRINT - Melhorador de Imagens")
        root.geometry("920x700")
        root.minsize(820, 640)
        root.configure(bg="white")

        self.fila = queue.Queue()
        self.cancelar = threading.Event()
        self.rodando = False
        self.itens = {}  # iid -> Path

        try:
            root.iconbitmap(str(BASE / "icone.ico"))
        except Exception:
            pass

        self._estilo()
        self._logo()
        self._lista()
        self._opcoes()
        self._rodape()
        self.root.after(100, self._ler_fila)

    # ---------- visual ----------
    def _estilo(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
        st.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        st.configure("Red.Horizontal.TProgressbar", troughcolor="#E6E6E6",
                     background=VERMELHO, bordercolor="#E6E6E6",
                     lightcolor=VERMELHO, darkcolor=VERMELHO)
        st.configure("TRadiobutton", background="white", font=("Segoe UI", 10))
        st.configure("TCheckbutton", background="white", font=("Segoe UI", 10))
        st.configure("TLabel", background="white", font=("Segoe UI", 10))
        st.configure("TScale", background="white")

    def _botao(self, pai, texto, comando, principal=False, **kw):
        cor = VERMELHO if principal else "#E9E9E9"
        fg = "white" if principal else "#222222"
        b = tk.Button(pai, text=texto, command=comando, bg=cor, fg=fg,
                      activebackground=VERMELHO_ESCURO if principal else "#D6D6D6",
                      activeforeground="white" if principal else "#222222",
                      relief="flat", bd=0, padx=14, pady=7, cursor="hand2",
                      font=("Segoe UI", 10, "bold" if principal else "normal"), **kw)
        return b

    def _logo(self):
        topo = tk.Frame(self.root, bg="white")
        topo.pack(fill="x", padx=20, pady=(14, 6))
        try:
            img = Image.open(BASE / "logo.png").convert("RGBA")
            w = 330
            img = img.resize((w, int(img.height * w / img.width)), Image.LANCZOS)
            self.logo_img = ImageTk.PhotoImage(img)
            tk.Label(topo, image=self.logo_img, bg="white").pack(side="left")
        except Exception:
            tk.Label(topo, text="ED-PRINT", fg=VERMELHO, bg="white",
                     font=("Segoe UI", 28, "bold")).pack(side="left")
        tk.Label(topo, text="Melhorador de Imagens", bg="white", fg="#444444",
                 font=("Segoe UI", 15)).pack(side="right", pady=14)
        tk.Frame(self.root, bg=VERMELHO, height=3).pack(fill="x", padx=20)

    def _lista(self):
        barra = tk.Frame(self.root, bg="white")
        barra.pack(fill="x", padx=20, pady=(12, 6))
        self.b_add = self._botao(barra, "+ Adicionar fotos", self.add_fotos, principal=True)
        self.b_add.pack(side="left")
        self.b_pasta = self._botao(barra, "Adicionar pasta", self.add_pasta)
        self.b_pasta.pack(side="left", padx=6)
        self.b_rem = self._botao(barra, "Remover selecionadas", self.remover)
        self.b_rem.pack(side="left")
        self.b_limpar = self._botao(barra, "Limpar lista", self.limpar)
        self.b_limpar.pack(side="left", padx=6)
        self.lbl_qtd = tk.Label(barra, text="0 fotos", bg="white", fg="#666666",
                                font=("Segoe UI", 10))
        self.lbl_qtd.pack(side="right")

        quadro = tk.Frame(self.root, bg="white")
        quadro.pack(fill="both", expand=True, padx=20, pady=4)
        cols = ("arquivo", "dim", "status")
        self.tree = ttk.Treeview(quadro, columns=cols, show="headings", selectmode="extended")
        self.tree.heading("arquivo", text="Arquivo")
        self.tree.heading("dim", text="Tamanho original")
        self.tree.heading("status", text="Situação")
        self.tree.column("arquivo", width=420)
        self.tree.column("dim", width=130, anchor="center")
        self.tree.column("status", width=230)
        sb = ttk.Scrollbar(quadro, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def _opcoes(self):
        caixa = tk.Frame(self.root, bg=CINZA)
        caixa.pack(fill="x", padx=20, pady=(8, 4))
        for i in range(3):
            caixa.columnconfigure(i, weight=1)

        # suavização
        f1 = tk.Frame(caixa, bg=CINZA)
        f1.grid(row=0, column=0, sticky="nsew", padx=12, pady=10)
        tk.Label(f1, text="Suavização", bg=CINZA, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.suav = tk.DoubleVar(value=0.3)
        self.lbl_suav = tk.Label(f1, text="0.30", bg=CINZA, fg=VERMELHO,
                                 font=("Segoe UI", 12, "bold"))
        self.lbl_suav.pack(anchor="w")
        esc = ttk.Scale(f1, from_=0, to=1, variable=self.suav, command=self._mudou_suav)
        esc.pack(fill="x")
        tk.Label(f1, text="menor = mais textura (borra menos)\nmaior = mais limpo (borra mais)",
                 bg=CINZA, fg="#666666", font=("Segoe UI", 8), justify="left").pack(anchor="w")

        # escala + formato
        f2 = tk.Frame(caixa, bg=CINZA)
        f2.grid(row=0, column=1, sticky="nsew", padx=12, pady=10)
        tk.Label(f2, text="Ampliar", bg=CINZA, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.escala = tk.IntVar(value=4)
        linha = tk.Frame(f2, bg=CINZA)
        linha.pack(anchor="w")
        tk.Radiobutton(linha, text="2x", variable=self.escala, value=2, bg=CINZA,
                       activebackground=CINZA, font=("Segoe UI", 10)).pack(side="left")
        tk.Radiobutton(linha, text="4x", variable=self.escala, value=4, bg=CINZA,
                       activebackground=CINZA, font=("Segoe UI", 10)).pack(side="left", padx=8)
        tk.Label(f2, text="Salvar como", bg=CINZA, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 0))
        self.formato = tk.StringVar(value="png")
        linha2 = tk.Frame(f2, bg=CINZA)
        linha2.pack(anchor="w")
        tk.Radiobutton(linha2, text="PNG (melhor)", variable=self.formato, value="png", bg=CINZA,
                       activebackground=CINZA, font=("Segoe UI", 10)).pack(side="left")
        tk.Radiobutton(linha2, text="JPG (menor)", variable=self.formato, value="jpg", bg=CINZA,
                       activebackground=CINZA, font=("Segoe UI", 10)).pack(side="left", padx=8)

        # saída
        f3 = tk.Frame(caixa, bg=CINZA)
        f3.grid(row=0, column=2, sticky="nsew", padx=12, pady=10)
        tk.Label(f3, text="Pasta de saída", bg=CINZA, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.saida = tk.StringVar(value=str(BASE / "saida"))
        tk.Entry(f3, textvariable=self.saida, font=("Segoe UI", 9), relief="flat").pack(fill="x", pady=3, ipady=3)
        linha3 = tk.Frame(f3, bg=CINZA)
        linha3.pack(anchor="w", pady=2)
        self._botao(linha3, "Escolher...", self.escolher_saida).pack(side="left")
        self._botao(linha3, "Abrir pasta", self.abrir_saida).pack(side="left", padx=6)
        self.refazer = tk.BooleanVar(value=False)
        tk.Checkbutton(f3, text="Refazer se já existir", variable=self.refazer, bg=CINZA,
                       activebackground=CINZA, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _rodape(self):
        rod = tk.Frame(self.root, bg="white")
        rod.pack(fill="x", padx=20, pady=(6, 14))
        self.lbl_status = tk.Label(rod, text="Adicione as fotos e clique em Melhorar.",
                                   bg="white", fg="#333333", font=("Segoe UI", 10), anchor="w")
        self.lbl_status.pack(fill="x")
        self.barra_foto = ttk.Progressbar(rod, style="Red.Horizontal.TProgressbar", maximum=100)
        self.barra_foto.pack(fill="x", pady=(4, 2))
        self.lbl_eta = tk.Label(rod, text="", bg="white", fg="#666666",
                                font=("Segoe UI", 9), anchor="w")
        self.lbl_eta.pack(fill="x")
        botoes = tk.Frame(rod, bg="white")
        botoes.pack(fill="x", pady=(8, 0))
        self.b_go = self._botao(botoes, "MELHORAR IMAGENS", self.iniciar, principal=True)
        self.b_go.configure(font=("Segoe UI", 12, "bold"), padx=26, pady=10)
        self.b_go.pack(side="left")
        self.b_vetor = self._botao(botoes, "VETORIZAR (SVG)", lambda: self.iniciar(vetor=True))
        self.b_vetor.pack(side="left", padx=(10, 0))
        self.b_separar = self._botao(botoes, "SEPARAR OBJETOS",
                                     lambda: self.iniciar(separar=True))
        tk.Label(botoes, text="Cores:", bg="white").pack(side="left", padx=(10, 4))
        self.cores = tk.StringVar(value="Auto")
        ttk.Combobox(botoes, textvariable=self.cores, width=5, state="readonly",
                     values=["Auto", "2", "3", "4", "5", "6", "8", "12", "16", "24", "32"]).pack(side="left")
        self.b_separar.pack(side="left", padx=(10, 0))
        self.b_cancel = self._botao(botoes, "Cancelar", self.pedir_cancelar)
        self.b_cancel.configure(state="disabled")
        self.b_cancel.pack(side="left", padx=10)

    # ---------- ações ----------
    def _mudou_suav(self, _=None):
        v = round(self.suav.get() / 0.05) * 0.05
        self.lbl_suav.configure(text=f"{v:.2f}")

    def _atualiza_qtd(self):
        n = len(self.itens)
        self.lbl_qtd.configure(text=f"{n} foto" + ("" if n == 1 else "s"))

    def _adicionar(self, caminhos):
        for c in caminhos:
            c = Path(c)
            iid = str(c)
            if iid in self.itens or c.suffix.lower() not in EXTENSOES:
                continue
            try:
                with Image.open(c) as im:
                    dim = f"{im.width} x {im.height}"
            except Exception:
                dim = "?"
            self.itens[iid] = c
            self.tree.insert("", "end", iid=iid, values=(c.name, dim, "Aguardando"))
        self._atualiza_qtd()

    def add_fotos(self):
        arqs = filedialog.askopenfilenames(
            title="Escolha as fotos",
            filetypes=[("Imagens", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"), ("Todos", "*.*")])
        self._adicionar(arqs)

    def add_pasta(self):
        pasta = filedialog.askdirectory(title="Escolha a pasta com as fotos")
        if pasta:
            self._adicionar(sorted(Path(pasta).iterdir()))

    def remover(self):
        for iid in self.tree.selection():
            self.tree.delete(iid)
            self.itens.pop(iid, None)
        self._atualiza_qtd()

    def limpar(self):
        for iid in list(self.itens):
            self.tree.delete(iid)
        self.itens.clear()
        self._atualiza_qtd()

    def escolher_saida(self):
        pasta = filedialog.askdirectory(title="Onde salvar as fotos melhoradas?")
        if pasta:
            self.saida.set(pasta)

    def abrir_saida(self):
        pasta = Path(self.saida.get())
        pasta.mkdir(parents=True, exist_ok=True)
        os.startfile(pasta)

    def _travar(self, rodando):
        self.rodando = rodando
        est = "disabled" if rodando else "normal"
        for b in (self.b_add, self.b_pasta, self.b_rem, self.b_limpar, self.b_go, self.b_vetor,
                  self.b_separar):
            b.configure(state=est)
        self.b_cancel.configure(state="normal" if rodando else "disabled")

    def iniciar(self, vetor=False, separar=False):
        if not self.itens:
            messagebox.showinfo("ED-PRINT", "Adicione pelo menos uma foto primeiro.")
            return
        pasta = Path(self.saida.get())
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            messagebox.showerror("ED-PRINT", f"Não consegui usar a pasta de saída:\n{e}")
            return
        suav = round(self.suav.get() / 0.05) * 0.05
        suav = min(max(suav, 0.0), 1.0)
        itens = list(self.itens.items())
        self.cancelar.clear()
        for iid, _ in itens:
            self.tree.set(iid, "status", "Aguardando")
        self._travar(True)
        self.barra_foto["value"] = 0
        threading.Thread(
            target=self._trabalho,
            args=(itens, suav, self.escala.get(), self.formato.get(), pasta, self.refazer.get(), vetor,
                  0 if self.cores.get() == "Auto" else int(self.cores.get()), separar),
            daemon=True).start()

    def pedir_cancelar(self):
        self.cancelar.set()
        self.lbl_status.configure(text="Cancelando... (termina o pedaço atual)")

    # ---------- trabalho em segundo plano ----------
    def _trabalho(self, itens, suav, escala, fmt, pasta, refazer, vetor, cores, separar):
        q = self.fila
        try:
            q.put(("status", "Carregando o programa de IA (na primeira vez demora um pouco)..."))
            import melhorar
            melhorar.baixar_modelos()
            modelo = melhorar.carregar_modelo(suav)
            ok = 0
            total = len(itens)
            for n, (iid, caminho) in enumerate(itens, 1):
                if self.cancelar.is_set():
                    break
                destino = pasta / (f"{caminho.stem}_vetor.svg" if vetor else f"{caminho.stem}_melhorada.{fmt}")
                if separar:
                    destino = pasta / f"{caminho.stem}_objetos"
                if destino.exists() and not refazer:
                    q.put(("item", iid, "Já existe (pulada)"))
                    continue
                q.put(("item", iid, "Processando..."))
                q.put(("status", f"Foto {n} de {total}: {caminho.name}"))
                inicio = time.time()

                def prog(i, t, inicio=inicio):
                    q.put(("prog", i, t, time.time() - inicio))

                try:
                    qtd = None
                    if separar:
                        qtd = melhorar.separar_arquivo(modelo, caminho, destino, prog,
                                                       self.cancelar.is_set)
                    elif vetor:
                        melhorar.vetorizar_arquivo(modelo, caminho, destino, cores, prog,
                                                   self.cancelar.is_set)
                    else:
                        melhorar.processar_arquivo(modelo, caminho, destino, escala, fmt, prog,
                                                   self.cancelar.is_set)
                    extra = f": {qtd} objetos" if qtd else ""
                    q.put(("item", iid, f"Pronta{extra} ({int(time.time() - inicio)}s)"))
                    ok += 1
                except melhorar.Cancelado:
                    q.put(("item", iid, "Cancelada"))
                    break
                except Exception as e:
                    q.put(("item", iid, f"Erro: {e}"))
            q.put(("fim", ok))
        except Exception:
            q.put(("erro", traceback.format_exc()))

    def _ler_fila(self):
        try:
            while True:
                m = self.fila.get_nowait()
                tipo = m[0]
                if tipo == "status":
                    self.lbl_status.configure(text=m[1])
                elif tipo == "item":
                    if self.tree.exists(m[1]):
                        self.tree.set(m[1], "status", m[2])
                elif tipo == "prog":
                    _, i, t, gasto = m
                    self.barra_foto["value"] = i / t * 100
                    resta = int(gasto / i * (t - i))
                    self.lbl_eta.configure(text=f"Esta foto: {i}/{t} pedaços - faltam cerca de {resta}s")
                elif tipo == "fim":
                    self._travar(False)
                    self.barra_foto["value"] = 0
                    self.lbl_eta.configure(text="")
                    if self.cancelar.is_set():
                        self.lbl_status.configure(text=f"Cancelado. {m[1]} foto(s) pronta(s).")
                    else:
                        self.lbl_status.configure(text=f"Terminou! {m[1]} foto(s) processada(s).")
                        if m[1] and messagebox.askyesno("ED-PRINT", "Pronto! Abrir a pasta com as fotos?"):
                            self.abrir_saida()
                elif tipo == "erro":
                    self._travar(False)
                    self.lbl_status.configure(text="Deu erro. Veja a mensagem.")
                    (BASE / "erro.log").write_text(m[1], encoding="utf-8")
                    messagebox.showerror("ED-PRINT - Erro",
                                         "Ocorreu um erro (salvo em erro.log):\n\n" + m[1][-900:])
        except queue.Empty:
            pass
        self.root.after(100, self._ler_fila)


def main():
    root = tk.Tk()

    def erro_tk(exc, val, tb):
        texto = "".join(traceback.format_exception(exc, val, tb))
        (BASE / "erro.log").write_text(texto, encoding="utf-8")
        messagebox.showerror("ED-PRINT - Erro", texto[-900:])

    root.report_callback_exception = erro_tk
    App(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        (BASE / "erro.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
