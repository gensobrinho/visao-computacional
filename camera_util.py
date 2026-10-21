import threading

import cv2

INDICE_WEBCAM = 0


def criar_captura(indice=INDICE_WEBCAM):
    camera = cv2.VideoCapture(indice, cv2.CAP_DSHOW)

    if camera.isOpened():
        return camera

    camera.release()
    return cv2.VideoCapture(indice)


class LeitorWebcam:
    def __init__(self):
        self.camera = None
        self._bloqueio = threading.Lock()

    def abrir(self):
        if self.camera is not None:
            return self.camera.isOpened()

        self.camera = criar_captura()
        return self.camera.isOpened()

    def fechar(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None

    def ler_frame(self):
        if self.camera is None:
            return None

        with self._bloqueio:
            sucesso, frame = self.camera.read()

        if not sucesso:
            return None

        return frame
