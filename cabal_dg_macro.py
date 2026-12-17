# -*- coding: utf-8 -*-
"""
Cabal DG Macro - editor de macros por DG / Boss / Classe
Requisitos (Windows):  pip install pydirectinput pygetwindow keyboard
Rode como Administrador se o jogo estiver aberto como Administrador.
Dados salvos em cabal_macros.json (ao lado do script).
"""
import json, os, sys, time, threading, copy
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

try:
    import pydirectinput as pdi
    pdi.PAUSE = 0
    import pygetwindow as gw
except ImportError:
    pdi = gw = None
try:
    import keyboard
except ImportError:
    keyboard = None

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

ARQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cabal_macros.json")

CLASSES = ["Warrior (WA)", "Blader (BL)", "Wizard (WI)", "Force Archer (FA)",
           "Force Shielder (FS)", "Force Blader (FB)", "Gladiator (GL)",
           "Force Gunner (FG)", "Dark Mage (DM)"]

DUNGEONS = {
    "Mission Dungeon": [
        "Lake in Dusk", "Ruina Station", "Tower of the Dead B1F", "Volcanic Citadel",
        "Tower of the Dead B2F", "Forgotten Temple B1F", "Forgotten Temple B2F",
        "Forgotten Temple B2F (Awakened)", "Forbidden Island", "Forbidden Island (Awakened)",
        "Illusion Castle Underworld", "Illusion Castle Underworld (Apocrypha)",
        "Illusion Castle Radiant Hall", "Illusion Castle Radiant Hall (Apocrypha)",
        "Holy Windmill", "Altar of Siena B1F", "Altar of Siena B2F", "Maquinas Outpost",
        "Holy Keldrasil", "Tower of the Dead B3F", "Flame Dimension", "Abandoned City",
        "Legend Arena", "Devil's Tower (Part 1)", "Devil's Tower (Part 2)",
        "Glacies Inferna", "Edge of Phantom", "Forgotten Temple B3F", "Acheron Arena",
        "Pandemonium", "Flame Nest", "Ancient Tomb", "Frozen Canyon", "Mirage Island",
        "Labyrinth", "Garden of Dust", "Mandalart's Legacy",
    ],
    "DX Dungeon": ["Panic Cave", "Steamer Crazy", "Catacomb Frost", "Lava Hellfire",
                   "Hazardous Valley"],
    "Chaos Arena": [f"Chaos Arena Lv. {i}" for i in range(1, 8)] + ["Eternal Chaos Arena"],
}

DEFAULT_CONFIG = {
    "janela": "CABAL",
    "bm_teclas": {"BM1": "z", "BM2": "x", "BM3": "c"},   # AJUSTE para o seu keybind
    "tecla_parar": "f10",
    "atraso_tecla": 0.06,
}

def dados_padrao():
    dgs = {}
    for cat, nomes in DUNGEONS.items():
        for n in nomes:
            dgs[n] = {"categoria": cat, "bosses": {"Boss Final": {}}}
    return {"config": copy.deepcopy(DEFAULT_CONFIG), "dungeons": dgs}

def carregar():
    if os.path.exists(ARQ):
        try:
            with open(ARQ, encoding="utf-8") as f:
                d = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                d.setdefault("config", {}).setdefault(k, v)
            return d
        except Exception:
            pass
    return dados_padrao()

def salvar(d):
    with open(ARQ, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

def descricao(p):
    t = p["tipo"]
    if t == "clicar":
        return f"Clicar ({p['botao']}) em x={p['x']}, y={p['y']}  | espera {p['espera']}s"
    if t == "tecla":
        return f"Tecla [{p['tecla']}]  | espera {p['espera']}s"
    if t == "skill":
        return (f"Skill: {p['bm']} + [{p['tecla']}] x{p['repetir']} "
                f"a cada {p['intervalo']}s")
    if t == "esperar":
        return f"Esperar {p['segundos']}s"
    return str(p)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cabal DG Macro")
        self.geometry("920x620")
        self.d = carregar()
        self.rodando = False
        self.parar = threading.Event()
        self._montar()
        self._atualizar_dgs()
        if keyboard:
            try:
                keyboard.add_hotkey(self.d["config"]["tecla_parar"], self.parar_macro)
            except Exception:
                pass

    # ---------- UI ----------
    def _montar(self):
        top = ttk.Frame(self, padding=8); top.pack(fill="x")
        self.v_classe = tk.StringVar(value=CLASSES[0])
        self.v_cat = tk.StringVar(value=list(DUNGEONS)[0])
        self.v_dg = tk.StringVar(); self.v_boss = tk.StringVar()

        ttk.Label(top, text="Classe").grid(row=0, column=0, sticky="w")
        c = ttk.Combobox(top, textvariable=self.v_classe, values=CLASSES, state="readonly", width=20)
        c.grid(row=1, column=0, padx=4); c.bind("<<ComboboxSelected>>", lambda e: self._listar())
        ttk.Label(top, text="Tipo").grid(row=0, column=1, sticky="w")
        t = ttk.Combobox(top, textvariable=self.v_cat, values=list(DUNGEONS), state="readonly", width=16)
        t.grid(row=1, column=1, padx=4); t.bind("<<ComboboxSelected>>", lambda e: self._atualizar_dgs())
        ttk.Label(top, text="DG").grid(row=0, column=2, sticky="w")
        self.cb_dg = ttk.Combobox(top, textvariable=self.v_dg, state="readonly", width=34)
        self.cb_dg.grid(row=1, column=2, padx=4); self.cb_dg.bind("<<ComboboxSelected>>", lambda e: self._atualizar_bosses())
        ttk.Label(top, text="Boss").grid(row=0, column=3, sticky="w")
        self.cb_boss = ttk.Combobox(top, textvariable=self.v_boss, state="readonly", width=22)
        self.cb_boss.grid(row=1, column=3, padx=4); self.cb_boss.bind("<<ComboboxSelected>>", lambda e: self._listar())
        ttk.Button(top, text="+ Boss", width=8, command=self.add_boss).grid(row=1, column=4, padx=2)
        ttk.Button(top, text="- Boss", width=8, command=self.del_boss).grid(row=1, column=5, padx=2)
        ttk.Button(top, text="+ DG", width=8, command=self.add_dg).grid(row=1, column=6, padx=2)

        mid = ttk.Frame(self, padding=8); mid.pack(fill="both", expand=True)
        self.lista = tk.Listbox(mid, font=("Consolas", 10), activestyle="none")
        self.lista.pack(side="left", fill="both", expand=True)
        bt = ttk.Frame(mid); bt.pack(side="left", fill="y", padx=8)
        for txt, cmd in [("Capturar clique (3s)", self.cap_clique), ("Adicionar tecla", self.add_tecla),
                         ("Adicionar skill (BM)", self.add_skill), ("Adicionar espera", self.add_espera),
                         ("Subir", lambda: self.mover(-1)), ("Descer", lambda: self.mover(1)),
                         ("Remover passo", self.remover), ("Configurações", self.config)]:
            ttk.Button(bt, text=txt, command=cmd, width=22).pack(pady=3)

        bot = ttk.Frame(self, padding=8); bot.pack(fill="x")
        ttk.Label(bot, text="Repetir macro:").pack(side="left")
        self.v_rep = tk.IntVar(value=1)
        ttk.Spinbox(bot, from_=1, to=9999, textvariable=self.v_rep, width=6).pack(side="left", padx=4)
        ttk.Button(bot, text="▶ Iniciar (5s)", command=self.iniciar).pack(side="left", padx=8)
        ttk.Button(bot, text="■ Parar", command=self.parar_macro).pack(side="left")
        self.status = ttk.Label(bot, text="Parada global: F10"); self.status.pack(side="right")

    # ---------- dados ----------
    def _atualizar_dgs(self):
        nomes = [n for n, v in self.d["dungeons"].items() if v["categoria"] == self.v_cat.get()]
        self.cb_dg["values"] = nomes
        self.v_dg.set(nomes[0] if nomes else "")
        self._atualizar_bosses()

    def _atualizar_bosses(self):
        dg = self.d["dungeons"].get(self.v_dg.get())
        nomes = list(dg["bosses"]) if dg else []
        self.cb_boss["values"] = nomes
        self.v_boss.set(nomes[0] if nomes else "")
        self._listar()

    def _passos(self):
        dg = self.d["dungeons"].get(self.v_dg.get())
        if not dg or self.v_boss.get() not in dg["bosses"]:
            return None
        return dg["bosses"][self.v_boss.get()].setdefault(self.v_classe.get(), [])

    def _listar(self):
        self.lista.delete(0, "end")
        p = self._passos()
        for i, s in enumerate(p or [], 1):
            self.lista.insert("end", f"{i:02d}. {descricao(s)}")

    def _novo(self, passo):
        p = self._passos()
        if p is None:
            messagebox.showwarning("Aviso", "Selecione DG e boss primeiro."); return
        p.append(passo); salvar(self.d); self._listar()

    # ---------- edição ----------
    def add_boss(self):
        dg = self.d["dungeons"].get(self.v_dg.get())
        n = simpledialog.askstring("Novo boss", "Nome do boss:")
        if dg and n and n not in dg["bosses"]:
            dg["bosses"][n] = {}; salvar(self.d); self._atualizar_bosses(); self.v_boss.set(n); self._listar()

    def del_boss(self):
        dg = self.d["dungeons"].get(self.v_dg.get())
        if dg and self.v_boss.get() and messagebox.askyesno("Remover", f"Remover {self.v_boss.get()}?"):
            dg["bosses"].pop(self.v_boss.get(), None); salvar(self.d); self._atualizar_bosses()

    def add_dg(self):
        n = simpledialog.askstring("Nova DG", "Nome da DG:")
        if n and n not in self.d["dungeons"]:
            self.d["dungeons"][n] = {"categoria": self.v_cat.get(), "bosses": {"Boss Final": {}}}
            salvar(self.d); self._atualizar_dgs(); self.v_dg.set(n); self._atualizar_bosses()

    def _rect(self):
        if not gw: return None
        w = gw.getWindowsWithTitle(self.d["config"]["janela"])
        return w[0] if w else None

    def cap_clique(self):
        self.status.config(text="Posicione o mouse no ponto... 3s")
        self.after(3000, self._capturar)

    def _capturar(self):
        import ctypes
        pt = ctypes.wintypes.POINT() if hasattr(ctypes, "wintypes") else None
        try:
            import ctypes.wintypes as wt
            pt = wt.POINT(); ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)); x, y = pt.x, pt.y
        except Exception:
            x, y = self.winfo_pointerx(), self.winfo_pointery()
        w = self._rect()
        if w: x, y = x - w.left, y - w.top
        else: messagebox.showinfo("Aviso", "Janela do jogo não encontrada; salvando coordenada absoluta.")
        botao = "right" if messagebox.askyesno("Botão", "Clique com botão DIREITO? (Não = esquerdo)") else "left"
        esp = simpledialog.askfloat("Espera", "Esperar quantos segundos após o clique?", initialvalue=1.0) or 0
        self._novo({"tipo": "clicar", "x": x, "y": y, "botao": botao, "espera": esp})
        self.status.config(text="Parada global: F10")

    def add_tecla(self):
        k = simpledialog.askstring("Tecla", "Tecla (ex.: f3, 1, space, a):")
        if k:
            e = simpledialog.askfloat("Espera", "Espera após (s):", initialvalue=0.3) or 0
            self._novo({"tipo": "tecla", "tecla": k.lower(), "espera": e})

    def add_skill(self):
        bm = simpledialog.askstring("Modo de batalha", "BM1, BM2 ou BM3:", initialvalue="BM3")
        if not bm or bm.upper() not in self.d["config"]["bm_teclas"]: return
        k = simpledialog.askstring("Skill", "Tecla da skill (ex.: a, 1, f2):")
        if not k: return
        r = simpledialog.askinteger("Repetir", "Quantas vezes usar:", initialvalue=10) or 1
        i = simpledialog.askfloat("Intervalo", "Intervalo entre usos (s):", initialvalue=0.8) or 0.5
        self._novo({"tipo": "skill", "bm": bm.upper(), "tecla": k.lower(), "repetir": r, "intervalo": i})

    def add_espera(self):
        s = simpledialog.askfloat("Esperar", "Segundos:", initialvalue=2.0)
        if s: self._novo({"tipo": "esperar", "segundos": s})

    def remover(self):
        p = self._passos(); s = self.lista.curselection()
        if p and s: p.pop(s[0]); salvar(self.d); self._listar()

    def mover(self, d):
        p = self._passos(); s = self.lista.curselection()
        if not p or not s: return
        i = s[0]; j = i + d
        if 0 <= j < len(p):
            p[i], p[j] = p[j], p[i]; salvar(self.d); self._listar(); self.lista.selection_set(j)

    def config(self):
        c = self.d["config"]
        j = simpledialog.askstring("Janela", "Título da janela do jogo:", initialvalue=c["janela"])
        if j: c["janela"] = j
        for bm in ("BM1", "BM2", "BM3"):
            k = simpledialog.askstring("Tecla " + bm, f"Tecla que ativa {bm}:", initialvalue=c["bm_teclas"][bm])
            if k: c["bm_teclas"][bm] = k.lower()
        salvar(self.d)

    # ---------- execução ----------
    def iniciar(self):
        if not pdi:
            messagebox.showerror("Erro", "Instale: pip install pydirectinput pygetwindow keyboard"); return
        p = self._passos()
        if not p: messagebox.showwarning("Aviso", "Nenhum passo nesta macro."); return
        if self.rodando: return
        self.parar.clear(); self.rodando = True
        threading.Thread(target=self._rodar, args=(list(p), self.v_rep.get()), daemon=True).start()

    def parar_macro(self):
        self.parar.set()

    def _esp(self, s):
        fim = time.time() + s
        while time.time() < fim and not self.parar.is_set():
            time.sleep(0.02)

    def _tecla(self, k):
        pdi.keyDown(k); time.sleep(self.d["config"]["atraso_tecla"]); pdi.keyUp(k)

    def _st(self, t): self.after(0, lambda: self.status.config(text=t))

    def _rodar(self, passos, reps):
        try:
            for c in range(5, 0, -1):
                self._st(f"Começando em {c}s... (F10 para parar)"); self._esp(1)
                if self.parar.is_set(): return
            w = self._rect()
            if w:
                try: w.activate()
                except Exception: pass
                self._esp(0.5)
            for r in range(1, reps + 1):
                for n, s in enumerate(passos, 1):
                    if self.parar.is_set(): return
                    self._st(f"Rodada {r}/{reps} - passo {n}/{len(passos)}")
                    t = s["tipo"]
                    if t == "clicar":
                        ox, oy = (w.left, w.top) if w else (0, 0)
                        pdi.moveTo(ox + s["x"], oy + s["y"]); time.sleep(0.1)
                        pdi.click(button=s["botao"]); self._esp(s["espera"])
                    elif t == "tecla":
                        self._tecla(s["tecla"]); self._esp(s["espera"])
                    elif t == "skill":
                        self._tecla(self.d["config"]["bm_teclas"][s["bm"]]); self._esp(0.3)
                        for _ in range(s["repetir"]):
                            if self.parar.is_set(): return
                            self._tecla(s["tecla"]); self._esp(s["intervalo"])
                    elif t == "esperar":
                        self._esp(s["segundos"])
        finally:
            self.rodando = False; self._st("Parada global: F10")

if __name__ == "__main__":
    App().mainloop()
