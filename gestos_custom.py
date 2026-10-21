import json
import math
from pathlib import Path

from config import (
    CAMINHO_GESTOS,
    CAMINHO_GESTOS_MAO_CUSTOM,
    LIMITE_DISTANCIA_GESTO_CUSTOM,
)


def normalizar_mao(mao):
    wx, wy = mao[0].x, mao[0].y
    escala = math.hypot(mao[9].x - wx, mao[9].y - wy)

    if escala < 1e-6:
        escala = 1e-6

    return [[(ponto.x - wx) / escala, (ponto.y - wy) / escala] for ponto in mao]


def media_landmarks(amostras):
    if not amostras:
        return None

    num_pontos = len(amostras[0])
    resultado = []

    for indice in range(num_pontos):
        x = sum(amostra[indice][0] for amostra in amostras) / len(amostras)
        y = sum(amostra[indice][1] for amostra in amostras) / len(amostras)
        resultado.append([x, y])

    return resultado


def distancia_landmarks(a, b):
    return sum(math.dist(ponto_a, ponto_b) for ponto_a, ponto_b in zip(a, b)) / len(a)


def carregar_templates():
    caminho = Path(CAMINHO_GESTOS_MAO_CUSTOM)

    if not caminho.is_file():
        return {}

    with caminho.open("r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


def salvar_templates(templates):
    with open(CAMINHO_GESTOS_MAO_CUSTOM, "w", encoding="utf-8") as arquivo:
        json.dump(templates, arquivo, ensure_ascii=False, indent=4)


def salvar_template_gesto(nome, landmarks):
    templates = carregar_templates()
    templates[nome] = {
        "num_maos": 1,
        "landmarks": landmarks,
    }
    salvar_templates(templates)


EXTENSOES_IMAGEM = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def caminho_imagem_a_partir_do_nome(nome_arquivo):
    nome = nome_arquivo.strip().replace("\\", "/")

    if not nome:
        raise ValueError("Informe o nome ou caminho da imagem.")

    if "/" not in nome:
        return f"imagens/{nome}"

    return nome


def resolver_arquivo_imagem(caminho):
    """Aceita nome sem extensão e devolve caminho relativo do arquivo existente."""
    caminho = caminho_imagem_a_partir_do_nome(caminho)
    arquivo = Path(caminho)

    if arquivo.is_file():
        return caminho.replace("\\", "/")

    if arquivo.suffix:
        return caminho.replace("\\", "/")

    for extensao in EXTENSOES_IMAGEM:
        candidato = Path(f"{caminho}{extensao}")

        if candidato.is_file():
            return str(candidato).replace("\\", "/")

    return caminho.replace("\\", "/")


def registrar_imagem_gesto(nome_gesto, nome_arquivo_imagem):
    caminho_imagem = resolver_arquivo_imagem(nome_arquivo_imagem)

    with open(CAMINHO_GESTOS, "r", encoding="utf-8") as arquivo:
        gestos = json.load(arquivo)

    gestos[nome_gesto] = {"imagem": caminho_imagem}

    with open(CAMINHO_GESTOS, "w", encoding="utf-8") as arquivo:
        json.dump(gestos, arquivo, ensure_ascii=False, indent=4)

    return caminho_imagem


def reconhecer_gesto_custom(maos):
    if len(maos) != 1:
        return None

    templates = carregar_templates()
    mao_viva = normalizar_mao(maos[0])

    melhor_nome = None
    melhor_distancia = float("inf")

    for nome, dados in templates.items():
        if dados.get("num_maos", 1) != 1:
            continue

        distancia = distancia_landmarks(mao_viva, dados["landmarks"])

        if distancia < melhor_distancia:
            melhor_distancia = distancia
            melhor_nome = nome

    if melhor_nome is not None and melhor_distancia <= LIMITE_DISTANCIA_GESTO_CUSTOM:
        return melhor_nome

    return None
