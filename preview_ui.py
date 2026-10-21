import cv2
from PIL import Image, ImageTk

from config import PREVIEW_ALTURA, PREVIEW_LARGURA


def frame_para_foto(frame):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    imagem = Image.fromarray(rgb)
    imagem = imagem.resize((PREVIEW_LARGURA, PREVIEW_ALTURA))
    return ImageTk.PhotoImage(imagem)
