import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import cv2

from camera_util import LeitorWebcam
from config import (
    CAMINHO_IMAGEM_OCIOSA,
    CAMINHO_IMAGEM_PADRAO,
    INTERVALO_PREVIEW_MS,
    PREVIEW_ALTURA,
    PREVIEW_LARGURA,
)
from desenho import desenhar_mao, mostrar_gesto
from deteccao import (
    FaceLandmarker,
    HandLandmarker,
    analisar_frame,
    opcoes_maos,
    opcoes_rosto,
)
from exibicao import (
    ExibidorImagem,
    carregar_imagem_obrigatoria,
    carregar_imagens_gestos,
)
from gestos_custom import (
    registrar_imagem_gesto,
    salvar_template_gesto,
)
from gravacao import ServicoCameraMaos, coletar_template
from preview_ui import frame_para_foto


class DialogoCadastroGesto(tk.Toplevel):
    def __init__(self, pai, ao_salvar):
        super().__init__(pai)
        self.ao_salvar = ao_salvar
        self.resultado = None

        self.title("Cadastrar gesto")
        self.resizable(False, False)
        self.transient(pai)
        self.grab_set()

        ttk.Label(
            self,
            text="Informe o nome do gesto e o arquivo de imagem "
            "(ex.: meu-meme.png na pasta imagens/).",
            wraplength=360,
        ).grid(row=0, column=0, columnspan=2, padx=12, pady=(12, 8), sticky="w")

        ttk.Label(self, text="Nome do gesto:").grid(
            row=1, column=0, padx=12, pady=4, sticky="w"
        )
        self.campo_nome = ttk.Entry(self, width=40)
        self.campo_nome.grid(row=1, column=1, padx=12, pady=4)

        ttk.Label(self, text="Nome da imagem:").grid(
            row=2, column=0, padx=12, pady=4, sticky="w"
        )
        self.campo_imagem = ttk.Entry(self, width=40)
        self.campo_imagem.grid(row=2, column=1, padx=12, pady=4)

        botoes = ttk.Frame(self)
        botoes.grid(row=3, column=0, columnspan=2, pady=(8, 12))

        ttk.Button(botoes, text="Salvar", command=self._salvar).pack(
            side=tk.LEFT, padx=6
        )
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(
            side=tk.LEFT, padx=6
        )

        self.campo_nome.focus_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _salvar(self):
        nome = self.campo_nome.get().strip()
        imagem = self.campo_imagem.get().strip()

        if not nome:
            messagebox.showwarning("Cadastro", "Informe o nome do gesto.", parent=self)
            return

        if not imagem:
            messagebox.showwarning(
                "Cadastro", "Informe o nome da imagem.", parent=self
            )
            return

        self.resultado = (nome, imagem)
        self.ao_salvar(nome, imagem)
        self.destroy()


class AbaGravarGesto(ttk.Frame):
    def __init__(self, pai, ao_ocupar_camera):
        super().__init__(pai)
        self.ao_ocupar_camera = ao_ocupar_camera
        self.servico = ServicoCameraMaos()
        self.gravando = False
        self._foto = None
        self._job_preview = None

        self.video = ttk.Label(
            self,
            text="Pré-visualização da câmera",
            width=int(PREVIEW_LARGURA / 10),
            anchor=tk.CENTER,
        )
        self.video.pack(padx=12, pady=12)

        self.status = ttk.Label(
            self,
            text="Posicione uma ou duas mãos na câmera (o gesto salva com 1 ou 2 mãos).",
        )
        self.status.pack(padx=12, pady=(0, 8))

        self.botao_gravar = ttk.Button(
            self, text="Gravar gesto", command=self._iniciar_gravacao
        )
        self.botao_gravar.pack(pady=(0, 12))

        self.landmarks_pendentes = None

    def ao_selecionar(self):
        if not self.servico.abrir():
            messagebox.showerror(
                "Webcam", "Não foi possível acessar a webcam.", parent=self
            )
            return

        self.ao_ocupar_camera(True)
        self.status.configure(text="Posicione uma mão na câmera.")
        self._atualizar_preview()

    def ao_sair(self):
        self._parar_preview()
        self.servico.fechar()
        self.ao_ocupar_camera(False)

    def _parar_preview(self):
        if self._job_preview is not None:
            self.after_cancel(self._job_preview)
            self._job_preview = None

    def _atualizar_preview(self):
        if self.gravando:
            return

        frame, maos = self.servico.capturar_frame()

        if frame is not None:
            altura, largura, _ = frame.shape

            for mao in maos:
                desenhar_mao(frame, mao, largura, altura)

            self._foto = frame_para_foto(frame)
            self.video.configure(image=self._foto, text="")
        else:
            self.video.configure(
                image="",
                text="Sem sinal da webcam.\nVerifique permissões e outros apps.",
            )

        self._job_preview = self.after(
            INTERVALO_PREVIEW_MS, self._atualizar_preview
        )

    def _iniciar_gravacao(self):
        if self.gravando:
            return

        self.gravando = True
        self.botao_gravar.configure(state=tk.DISABLED)
        self._parar_preview()

        def tarefa():
            landmarks, erro = coletar_template(
                self.servico,
                ao_atualizar=lambda texto: self.after(
                    0, lambda: self.status.configure(text=texto)
                ),
            )

            def finalizar():
                self.gravando = False
                self.botao_gravar.configure(state=tk.NORMAL)

                if erro:
                    self.status.configure(text=erro)
                    messagebox.showerror("Gravação", erro, parent=self)
                else:
                    self.landmarks_pendentes = landmarks
                    self.status.configure(text="Gesto capturado. Preencha o cadastro.")
                    DialogoCadastroGesto(self, self._cadastrar_gesto)

                if self.servico.camera is not None:
                    self._atualizar_preview()

            self.after(0, finalizar)

        threading.Thread(target=tarefa, daemon=True).start()

    def _cadastrar_gesto(self, nome, nome_imagem):
        try:
            caminho_imagem = registrar_imagem_gesto(nome, nome_imagem)
            salvar_template_gesto(nome, self.landmarks_pendentes)
            self.landmarks_pendentes = None
        except ValueError as erro:
            messagebox.showerror("Cadastro", str(erro), parent=self)
            return

        if not Path(caminho_imagem).is_file():
            messagebox.showwarning(
                "Cadastro",
                f"Gesto salvo, mas a imagem ainda não existe em:\n{caminho_imagem}\n\n"
                "Coloque o arquivo nesse caminho e reinicie a detecção.",
                parent=self,
            )
        else:
            messagebox.showinfo(
                "Cadastro",
                f"Gesto “{nome}” salvo.\n"
                "Inicie (ou reinicie) a detecção ao vivo para usar a imagem.",
                parent=self,
            )

        self.status.configure(text="Pronto para gravar outro gesto.")


class AbaAoVivo(ttk.Frame):
    def __init__(self, pai, camera_em_uso):
        super().__init__(pai)
        self.camera_em_uso = camera_em_uso
        self.leitor = LeitorWebcam()
        self._foto = None
        self._job_preview = None
        self.deteccao_ativa = False
        self.detector_rosto = None
        self.detector_maos = None
        self.exibidor = None
        self._gesto_atual = None
        self._inferencia_ocupada = False

        self.video = ttk.Label(
            self,
            text="Pré-visualização da câmera",
            width=int(PREVIEW_LARGURA / 10),
            anchor=tk.CENTER,
        )
        self.video.pack(padx=12, pady=12)

        ttk.Label(
            self,
            text="A câmera atualiza em tempo real; a detecção roda em segundo plano "
            "e mostra só o nome do gesto. O meme continua na janela ao lado.",
            wraplength=420,
        ).pack(padx=12, pady=(0, 8))

        self.botao = ttk.Button(
            self, text="Iniciar detecção", command=self._alternar_deteccao
        )
        self.botao.pack(pady=(0, 8))

        self.status = ttk.Label(self, text="")
        self.status.pack(padx=12, pady=(0, 12))

    def ao_selecionar(self):
        if not self.leitor.abrir():
            messagebox.showerror(
                "Webcam", "Não foi possível acessar a webcam.", parent=self
            )
            return

        self.camera_em_uso(True)
        self._atualizar_preview()

    def ao_sair(self):
        self._parar_deteccao()
        self._parar_preview()
        self.leitor.fechar()
        self.camera_em_uso(False)

    def _parar_preview(self):
        if self._job_preview is not None:
            self.after_cancel(self._job_preview)
            self._job_preview = None

    def _parar_deteccao(self):
        self.deteccao_ativa = False
        self._gesto_atual = None
        self._inferencia_ocupada = False
        self.botao.configure(text="Iniciar detecção")

        if self.detector_rosto is not None:
            self.detector_rosto.close()
            self.detector_rosto = None

        if self.detector_maos is not None:
            self.detector_maos.close()
            self.detector_maos = None

        if self.exibidor is not None:
            self.exibidor.encerrar()
            self.exibidor = None

        self.status.configure(text="")

    def _iniciar_deteccao(self):
        if self.deteccao_ativa:
            return

        try:
            self.exibidor = ExibidorImagem(
                carregar_imagens_gestos(),
                carregar_imagem_obrigatoria(CAMINHO_IMAGEM_PADRAO),
                carregar_imagem_obrigatoria(CAMINHO_IMAGEM_OCIOSA),
            )
            self.detector_rosto = FaceLandmarker.create_from_options(opcoes_rosto)
            self.detector_maos = HandLandmarker.create_from_options(opcoes_maos)
        except FileNotFoundError as erro:
            messagebox.showerror("Detecção", str(erro), parent=self)
            self._parar_deteccao()
            return

        self.deteccao_ativa = True
        self.botao.configure(text="Parar detecção")
        self.status.configure(text="Detecção ativa.")

    def _alternar_deteccao(self):
        if self.deteccao_ativa:
            self._parar_deteccao()
        else:
            self._iniciar_deteccao()

    def deteccao_esta_ativa(self):
        return self.deteccao_ativa

    def _disparar_inferencia(self, frame):
        if not self.deteccao_ativa or self._inferencia_ocupada:
            return

        self._inferencia_ocupada = True
        copia = frame.copy()
        tempo_ms = int(time.monotonic() * 1000)
        detector_rosto = self.detector_rosto
        detector_maos = self.detector_maos
        def trabalho():
            try:
                gesto = analisar_frame(
                    copia,
                    detector_rosto,
                    detector_maos,
                    tempo_ms,
                )
            except Exception:
                gesto = None

            def aplicar():
                if self.deteccao_ativa and self.exibidor is not None:
                    self._gesto_atual = gesto

                    if self.exibidor.tem_imagem(gesto):
                        self.exibidor.atualizar(gesto)
                    else:
                        self.exibidor.atualizar(None)

                self._inferencia_ocupada = False

            self.after(0, aplicar)

        threading.Thread(target=trabalho, daemon=True).start()

    def _atualizar_preview(self):
        frame = self.leitor.ler_frame()

        if frame is not None:
            if self.deteccao_ativa:
                mostrar_gesto(frame, self._gesto_atual)
                self._disparar_inferencia(frame)

            self._foto = frame_para_foto(frame)
            self.video.configure(image=self._foto, text="")
        else:
            self.video.configure(
                image="",
                text="Sem sinal da webcam.\nVerifique permissões e outros apps.",
            )

        self._job_preview = self.after(
            INTERVALO_PREVIEW_MS, self._atualizar_preview
        )


class AppPrincipal(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Expression Lab")
        self.geometry("680x720")
        self._camera_ocupada = False

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.aba_ao_vivo = AbaAoVivo(self.notebook, self._definir_camera_ocupada)
        self.aba_gravar = AbaGravarGesto(
            self.notebook, self._definir_camera_ocupada
        )

        self.notebook.add(self.aba_ao_vivo, text="Ao vivo")
        self.notebook.add(self.aba_gravar, text="Gravar gesto")

        self._indice_aba_anterior = 0
        self.notebook.bind("<<NotebookTabChanged>>", self._mudar_aba)
        self.after(100, self._iniciar_aba_padrao)

    def _iniciar_aba_padrao(self):
        self.aba_ao_vivo.ao_selecionar()

    def camera_em_uso(self):
        return self._camera_ocupada

    def _definir_camera_ocupada(self, ocupada):
        self._camera_ocupada = ocupada

    def _mudar_aba(self, evento):
        aba = evento.widget.select()
        indice = evento.widget.index(aba)
        nome = evento.widget.tab(aba, "text")

        self.aba_ao_vivo.ao_sair()
        self.aba_gravar.ao_sair()

        if nome == "Gravar gesto":
            if self.aba_ao_vivo.deteccao_esta_ativa():
                messagebox.showwarning(
                    "Câmera",
                    "Pare a detecção ao vivo antes de gravar um gesto.",
                    parent=self,
                )
                evento.widget.select(self._indice_aba_anterior)
                self._reativar_aba(self._indice_aba_anterior)
                return

            self.aba_gravar.ao_selecionar()
        else:
            self.aba_ao_vivo.ao_selecionar()

        self._indice_aba_anterior = indice

    def _reativar_aba(self, indice):
        if indice == 0:
            self.aba_ao_vivo.ao_selecionar()
        else:
            self.aba_gravar.ao_selecionar()

    def on_closing(self):
        self.aba_ao_vivo.ao_sair()
        self.aba_gravar.ao_sair()
        cv2.destroyAllWindows()
        self.destroy()


def iniciar():
    app = AppPrincipal()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
