"""PC kontrol arayuzu (Tkinter, ek kurulum gerektirmez).

Kullanim:  python pc_gui.py
Makine IP'sini ve portunu girip "Bağlan"a bas.
"""
import tkinter as tk
from tkinter import messagebox, ttk

from ballmachine.protocol.client import MachineClient

FALLBACK_MODES = [("flat", "Düz top"), ("topspin", "Topspin (ileri falso)"),
                  ("backspin", "Backspin (kesme)"), ("mixed", "Karışık")]
PLACEMENTS = [("fixed", "Sabit"), ("alternate", "Sağ-sol sırayla"),
              ("random", "Rastgele")]
KINDS = [("flat", "Düz"), ("topspin", "Topspin"), ("backspin", "Backspin")]
STATES = {"idle": "Beklemede", "arming": "ESC hazırlanıyor",
          "running": "Çalışıyor", "error": "HATA"}


class App(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        self.title("Masa Tenisi Top Makinesi")
        self.resizable(False, False)
        self.client = None
        self._build()
        self.after(500, self._poll)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---- Arayuz ----------------------------------------------------------
    def _build(self):
        pad = {"padx": 6, "pady": 4}

        conn = ttk.LabelFrame(self, text="Bağlantı")
        conn.grid(row=0, column=0, columnspan=2, sticky="ew", **pad)
        ttk.Label(conn, text="Adres").grid(row=0, column=0)
        self.host = tk.StringVar(value="127.0.0.1")
        ttk.Entry(conn, textvariable=self.host, width=18).grid(row=0, column=1)
        ttk.Label(conn, text="Port").grid(row=0, column=2)
        self.port = tk.StringVar(value="5555")
        ttk.Entry(conn, textvariable=self.port, width=6).grid(row=0, column=3)
        self.conn_btn = ttk.Button(conn, text="Bağlan", command=self._toggle_conn)
        self.conn_btn.grid(row=0, column=4, padx=6)
        self.conn_lbl = ttk.Label(conn, text="Bağlı değil", foreground="gray")
        self.conn_lbl.grid(row=0, column=5)

        modes = ttk.LabelFrame(self, text="Çalışma modu")
        modes.grid(row=1, column=0, sticky="nsew", **pad)
        self.mode = tk.StringVar(value="flat")
        for i, (name, label) in enumerate(FALLBACK_MODES):
            ttk.Radiobutton(modes, text=label, value=name,
                            variable=self.mode).grid(row=i, column=0, sticky="w")
        ttk.Label(modes, text="Karışık modda kullanılacaklar:").grid(
            row=len(FALLBACK_MODES), column=0, sticky="w", pady=(8, 0))
        self.mix = {}
        for i, (name, label) in enumerate(KINDS):
            v = tk.BooleanVar(value=True)
            self.mix[name] = v
            ttk.Checkbutton(modes, text=label, variable=v).grid(
                row=len(FALLBACK_MODES) + 1 + i, column=0, sticky="w", padx=12)

        sets = ttk.LabelFrame(self, text="Ayarlar")
        sets.grid(row=1, column=1, sticky="nsew", **pad)
        self.vars = {}
        # (anahtar, etiket, min, max, varsayilan, adim)
        sliders = [("speed", "Top hızı (%)", 0, 100, 50, 1),
                   ("spin", "Falso miktarı (%)", 0, 100, 50, 1),
                   ("pan_center", "Yatay yön merkezi (°)", -30, 30, 0, 1),
                   ("pan_spread", "Yatay sapma (°)", 0, 30, 0, 1),
                   ("tilt_center", "Dikey açı merkezi (°)", -10, 25, 0, 1),
                   ("tilt_spread", "Dikey sapma (°)", 0, 15, 0, 1),
                   ("speed_jitter", "Karışıkta hız sapması (±%)", 0, 30, 0, 1),
                   ("shot_interval", "Değişim aralığı (sn)*", 0.5, 10, 2.0, 0.1)]
        for i, (key, label, lo, hi, val, res) in enumerate(sliders):
            ttk.Label(sets, text=label).grid(row=i, column=0, sticky="w")
            v = tk.DoubleVar(value=val) if res < 1 else tk.IntVar(value=val)
            self.vars[key] = v
            tk.Scale(sets, from_=lo, to=hi, resolution=res, orient="horizontal",
                     length=220, variable=v).grid(row=i, column=1)
        row = len(sliders)
        self.placement = {}
        for axis, label in (("pan", "Yatay yerleşim"), ("tilt", "Dikey yerleşim")):
            ttk.Label(sets, text=label).grid(row=row, column=0, sticky="w")
            v = tk.StringVar(value=PLACEMENTS[0][1])
            self.placement[axis] = v
            ttk.Combobox(sets, textvariable=v, state="readonly",
                         values=[p[1] for p in PLACEMENTS], width=18).grid(
                row=row, column=1, sticky="w")
            row += 1
        ttk.Label(sets, text="* Top sensörü yoksa kullanılır",
                  foreground="gray").grid(row=row, column=0, columnspan=2,
                                          sticky="w")

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, columnspan=2, sticky="ew", **pad)
        ttk.Button(btns, text="Uygula", command=self._apply).pack(side="left", padx=4)
        ttk.Button(btns, text="Başlat", command=self._start).pack(side="left", padx=4)
        ttk.Button(btns, text="Durdur", command=self._stop).pack(side="left", padx=4)
        tk.Button(btns, text="ACİL STOP", bg="#c62828", fg="white",
                  font=("Segoe UI", 11, "bold"), command=self._estop).pack(
            side="right", padx=4)

        self.status_lbl = ttk.Label(self, text="-", justify="left",
                                    font=("Consolas", 10))
        self.status_lbl.grid(row=3, column=0, columnspan=2, sticky="w", **pad)

    # ---- Komutlar --------------------------------------------------------
    def _toggle_conn(self):
        if self.client:
            self._disconnect()
            return
        try:
            self.client = MachineClient(self.host.get(), int(self.port.get()))
            self.client.request("ping")
        except Exception as exc:
            self.client = None
            messagebox.showerror("Bağlantı", "Bağlanılamadı:\n%s" % exc)
            return
        self.conn_btn.config(text="Kes")
        self.conn_lbl.config(text="Bağlı", foreground="green")

    def _disconnect(self):
        if self.client:
            try:
                self.client.close()
            except Exception:
                pass
        self.client = None
        self.conn_btn.config(text="Bağlan")
        self.conn_lbl.config(text="Bağlı değil", foreground="gray")

    def _send(self, cmd, **fields):
        if not self.client:
            messagebox.showwarning("Bağlantı", "Önce makineye bağlan.")
            return None
        try:
            reply = self.client.request(cmd, **fields)
        except Exception as exc:
            self._disconnect()
            messagebox.showerror("Bağlantı", "Bağlantı koptu:\n%s" % exc)
            return None
        if not reply.get("ok"):
            messagebox.showerror("Makine", reply.get("error", "Bilinmeyen hata"))
            return None
        return reply

    def _collect_settings(self):
        s = {k: v.get() for k, v in self.vars.items()}
        for axis, var in self.placement.items():
            s[axis + "_placement"] = next(n for n, l in PLACEMENTS
                                          if l == var.get())
        s["mix"] = [k for k, v in self.mix.items() if v.get()]
        return s

    def _apply(self):
        settings = self._collect_settings()
        if not settings["mix"]:
            messagebox.showwarning("Ayar", "Karışık mod için en az bir tip seç.")
            return False
        if self._send("set_mode", mode=self.mode.get()) is None:
            return False
        return self._send("set", settings=settings) is not None

    def _start(self):
        if self._apply():
            self._send("start")

    def _stop(self):
        self._send("stop")

    def _estop(self):
        self._send("estop")

    # ---- Durum -----------------------------------------------------------
    def _poll(self):
        if self.client:
            try:
                st = self.client.request("status")["status"]
                shot = st["last_shot"]
                count = ("Geçen top: %d" % st["balls"] if st["ball_sensor"]
                         else "Atış ayarı: %d (sensör yok)" % st["shots"])
                lines = [
                    "Durum : %s" % STATES.get(st["state"], st["state"]),
                    "Mod   : %s   %s" % (st["mode"], count),
                    "Teker : üst %.0f%%  alt %.0f%%" % (
                        st["wheels"][0] * 100, st["wheels"][1] * 100),
                    "Açı   : yatay %.1f°  dikey %.1f°" % (
                        st["pan_deg"], st["tilt_deg"]),
                    "Son   : %s" % (
                        "%s, hız %s, falso %+d" % (
                            shot["kind"], shot["speed"], shot["spin"])
                        if shot else "-"),
                ]
                if st["last_error"]:
                    lines.append("Hata  : %s" % st["last_error"])
                self.status_lbl.config(text="\n".join(lines))
            except Exception:
                self._disconnect()
                self.status_lbl.config(text="Bağlantı koptu")
        self.after(500, self._poll)

    def _on_close(self):
        self._disconnect()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
