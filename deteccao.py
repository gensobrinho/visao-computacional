import cv2
import mediapipe as mp

from config import CAMINHO_MODELO_MAOS, CAMINHO_MODELO_ROSTO
from reconhecimento import reconhecer_gesto
from rosto import extrair_info_rosto

BaseOptions = mp.tasks.BaseOptions
FaceLandmarker = mp.tasks.vision.FaceLandmarker
FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions

opcoes_maos = HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=CAMINHO_MODELO_MAOS),
    running_mode=RunningMode.VIDEO,
    num_hands=2,
)

opcoes_rosto = FaceLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=CAMINHO_MODELO_ROSTO),
    running_mode=RunningMode.VIDEO,
    num_faces=1,
    output_face_blendshapes=True,
)


def detectar(frame, detector_rosto, detector_maos, tempo_ms):
    imagem_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    imagem_mp = mp.Image(image_format=mp.ImageFormat.SRGB, data=imagem_rgb)

    resultado_rosto = detector_rosto.detect_for_video(imagem_mp, tempo_ms)
    resultado_maos = detector_maos.detect_for_video(imagem_mp, tempo_ms)

    return resultado_rosto, resultado_maos


def analisar_frame(frame, detector_rosto, detector_maos, tempo_ms):
    resultado_rosto, resultado_maos = detectar(
        frame, detector_rosto, detector_maos, tempo_ms
    )

    altura, largura, _ = frame.shape
    maos = resultado_maos.hand_landmarks

    info_rosto = extrair_info_rosto(resultado_rosto, largura, altura)
    return reconhecer_gesto(maos, info_rosto, largura, altura)
