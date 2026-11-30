"""Verificação local do render e entrega de um arquivo com nome novo."""
import os
import shutil
import subprocess
from pathlib import Path


def codifica_mp4(executavel):
    if not executavel:
        return False
    try:
        resultado = subprocess.run(
            [executavel, "-hide_banner", "-encoders"], capture_output=True, text=True
        )
    except OSError:
        return False
    return (resultado.returncode == 0 and "libx264 " in resultado.stdout
            and " aac " in resultado.stdout)


def conferir(desenho=True):
    if desenho:
        try:
            from PIL import Image, ImageFont
            valido = hasattr(Image, "Resampling") and hasattr(ImageFont.FreeTypeFont, "getlength")
        except ImportError:
            valido = False
        if not valido:
            raise RuntimeError("Para desenhar, o Python precisa de Pillow 9.2 ou superior.")

    executavel = shutil.which("ffmpeg")
    if codifica_mp4(executavel):
        return executavel

    try:
        import imageio_ffmpeg
        executavel = imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, OSError, RuntimeError):
        executavel = None
    if codifica_mp4(executavel):
        return executavel
    raise RuntimeError("O ambiente precisa de FFmpeg com os codificadores libx264 e AAC. O pacote imageio-ffmpeg também pode fornecer o executável.")


def publicar(temporario, destino):
    # Os dois caminhos ficam no mesmo volume. A ligação publica a saída pronta de forma exclusiva.
    try:
        os.link(temporario, destino)
        return
    except FileExistsError:
        raise ValueError("Já existe uma saída com esse nome. Escolha outro nome.") from None
    except OSError:
        pass

    # Alguns volumes de saída em nuvem aceitam somente criação de arquivos comuns.
    criado = False
    try:
        with open(destino, "xb") as novo:
            criado = True
            with open(temporario, "rb") as leitura:
                shutil.copyfileobj(leitura, novo)
    except BaseException:
        if criado:
            Path(destino).unlink(missing_ok=True)
        raise
