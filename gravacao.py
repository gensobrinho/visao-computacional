import threading
import time

import cv2
import mediapipe as mp

from camera_util import criar_captura
from config import (
    CAMINHO_MODELO_MAOS,
    FRACAO_FRAMES_COM_MAO,
    FRAMES_AMOSTRA_GRAVACAO,
    SEGUNDOS_ESPERA_GRAVACAO,
)
from gestos_custom import (
    media_landmarks,
    media_multiplas_maos,
    normalizar_mao,
    normalizar_maos_detectadas,
)


BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode

opcoes_maos = HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=CAMINHO_MODELO_MAOS),
    running_mode=RunningMode.VIDEO,
    num_hands=2,
)


class ServicoCameraMaos:
    def __init__(self):
        self.detector = None
        self.camera = None
        self.tempo_ms = 0
        self._bloqueio = threading.Lock()

    def abrir(self):
        if self.camera is not None:
            return True

        self.detector = HandLandmarker.create_from_options(opcoes_maos)
        self.camera = criar_captura()

        return self.camera.isOpened()

    def fechar(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None

        if self.detector is not None:
            self.detector.close()
            self.detector = None

    def capturar_frame(self):
        if self.camera is None or self.detector is None:
            return None, []

        with self._bloqueio:
            sucesso, frame = self.camera.read()

            if not sucesso:
                return None, []

            self.tempo_ms = int(time.monotonic() * 1000)
            imagem_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            imagem_mp = mp.Image(image_format=mp.ImageFormat.SRGB, data=imagem_rgb)
            resultado = self.detector.detect_for_video(imagem_mp, self.tempo_ms)

        return frame, resultado.hand_landmarks


def coletar_template(servico, ao_atualizar=None):
    if ao_atualizar:
        ao_atualizar(f"Aguarde {SEGUNDOS_ESPERA_GRAVACAO}s…")

    inicio = time.monotonic()

    while time.monotonic() - inicio < SEGUNDOS_ESPERA_GRAVACAO:
        frame, maos = servico.capturar_frame()

        if frame is None:
            return None, "Não foi possível capturar da webcam."

        restante = SEGUNDOS_ESPERA_GRAVACAO - (time.monotonic() - inicio)

        if ao_atualizar:
            ao_atualizar(f"Gravando em {max(0, restante):.1f}s…")

        time.sleep(0.03)

    amostras_uma_mao = []
    amostras_duas_maos = []
    minimo_frames = FRAMES_AMOSTRA_GRAVACAO * FRACAO_FRAMES_COM_MAO

    for _ in range(FRAMES_AMOSTRA_GRAVACAO):
        frame, maos = servico.capturar_frame()

        if frame is None:
            return None, "Não foi possível capturar da webcam."

        _, largura, _ = frame.shape

        if len(maos) == 1:
            amostras_uma_mao.append(normalizar_mao(maos[0]))
        elif len(maos) == 2:
            amostras_duas_maos.append(normalizar_maos_detectadas(maos, largura))

        time.sleep(0.03)

    if len(amostras_duas_maos) >= minimo_frames:
        maos = media_multiplas_maos(amostras_duas_maos)

        if maos is None:
            return None, "Não foi possível montar o gesto."

        return {"num_maos": 2, "maos": maos}, None

    if len(amostras_uma_mao) >= minimo_frames:
        landmarks = media_landmarks(amostras_uma_mao)

        if landmarks is None:
            return None, "Não foi possível montar o gesto."

        return {"num_maos": 1, "maos": [landmarks]}, None

    return None, (
        "Mão não detectada o tempo suficiente. "
        "Mantenha uma ou duas mãos visíveis e estáveis e tente de novo."
    )
