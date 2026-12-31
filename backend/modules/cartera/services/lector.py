"""Lectura segura de CSV y Excel (.xlsx) por bloques, con límite de filas."""

import csv
import datetime
import io
import zipfile
from decimal import Decimal

import pandas as pd
from python_calamine import CalamineError, CalamineWorkbook

from core.exceptions import DomainError

TAMANO_BLOQUE = 5000
EXTENSIONES = ("csv", "xlsx")
# Un .xlsx es un ZIP: se limita su tamaño descomprimido para no agotar la memoria con archivos manipulados
MAX_XLSX_DESCOMPRIMIDO = 400 * 1024 * 1024


def _revisar_encabezados(encabezados, formato):
    if len(encabezados) < 2 or any(not h for h in encabezados):
        raise DomainError("ARCHIVO_INVALIDO", f"El archivo no tiene formato {formato} válido: encabezados vacíos o una sola columna.")
    if len(set(encabezados)) != len(encabezados):
        raise DomainError("ARCHIVO_INVALIDO", "El archivo tiene encabezados repetidos.")


def _texto_celda(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, bool):
        return "SI" if v else "NO"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else format(Decimal(repr(v)), "f")
    if isinstance(v, datetime.datetime):
        return v.isoformat(sep=" ", timespec="seconds") if v.time() != datetime.time() else v.date().isoformat()
    return str(v)


def abrir(ruta):
    """Detecta el formato por la extensión con que se guardó el archivo y comprueba que el contenido corresponda."""
    if str(ruta).endswith(".xlsx"):
        return _abrir_xlsx(ruta)
    with open(ruta, "rb") as fh:
        return detectar_formato(fh.read(65536))


def _abrir_xlsx(ruta):
    invalido = DomainError("ARCHIVO_INVALIDO", "El archivo no es un Excel (.xlsx) válido o está protegido con contraseña.")
    try:
        with zipfile.ZipFile(ruta) as z:
            if "xl/workbook.xml" not in z.namelist():
                raise invalido
            if sum(i.file_size for i in z.infolist()) > MAX_XLSX_DESCOMPRIMIDO:
                raise DomainError("ARCHIVO_DEMASIADO_GRANDE", "El contenido del Excel es demasiado grande para procesarlo. Divídalo en varios archivos.")
        # La primera hoja es la que se importa; las demás se ignoran
        hoja = CalamineWorkbook.from_path(str(ruta)).get_sheet_by_index(0, load_merged_cells=False)
    except (zipfile.BadZipFile, CalamineError, IndexError):
        raise invalido from None
    encabezados = [_texto_celda(c) for c in next(iter(hoja.iter_rows()), [])]
    while encabezados and not encabezados[-1]:
        encabezados.pop()
    if not encabezados:
        raise DomainError("ARCHIVO_VACIO", "La primera hoja del Excel está vacía o no tiene encabezados.")
    _revisar_encabezados(encabezados, "Excel")
    return {"hoja": hoja, "encabezados": encabezados}


def detectar_formato(muestra: bytes):
    """Verifica que el contenido sea texto CSV real en UTF-8 y detecta el separador (',' o ';')."""
    if b"\x00" in muestra[:4096]:
        raise DomainError("ARCHIVO_INVALIDO", "El archivo no tiene formato CSV (contenido binario).")
    encoding = "utf-8-sig" if muestra.startswith(b"\xef\xbb\xbf") else "utf-8"
    try:
        texto = muestra.decode(encoding)
    except UnicodeDecodeError as e:
        # la muestra puede cortar un carácter multibyte al final
        if e.start < len(muestra) - 4:
            raise DomainError("CODIFICACION_INVALIDA", "El archivo debe estar codificado en UTF-8.") from None
        texto = muestra[: e.start].decode(encoding)
    primera = texto.splitlines()[0] if texto.strip() else ""
    if not primera:
        raise DomainError("ARCHIVO_VACIO", "El archivo está vacío o no tiene encabezados.")
    sep = ";" if primera.count(";") > primera.count(",") else ","
    try:
        encabezados = next(csv.reader(io.StringIO(primera), delimiter=sep))
    except (csv.Error, StopIteration):
        raise DomainError("ARCHIVO_INVALIDO", "No se pudo interpretar la fila de encabezados.") from None
    encabezados = [h.strip() for h in encabezados]
    _revisar_encabezados(encabezados, "CSV")
    return {"encoding": encoding, "sep": sep, "encabezados": encabezados}


def _demasiadas_filas(max_filas):
    return DomainError("ARCHIVO_DEMASIADO_GRANDE", f"El archivo supera el límite de {max_filas:,} filas.".replace(",", "."))


def _bloques_xlsx(formato, max_filas):
    encabezados = formato["encabezados"]
    filas = iter(formato["hoja"].iter_rows())
    next(filas)
    bloque, total, vacias = [], 0, 0
    for celdas in filas:
        valores = [_texto_celda(c) for c in celdas[: len(encabezados)]]
        if not any(valores):  # Excel suele dejar filas en blanco al final; las intermedias conservan la numeración
            vacias += 1
            continue
        for _ in range(vacias):
            bloque.append(dict.fromkeys(encabezados, ""))
        total += vacias + 1
        vacias = 0
        if total > max_filas:
            raise _demasiadas_filas(max_filas)
        bloque.append(dict(zip(encabezados, valores)))
        if len(bloque) >= TAMANO_BLOQUE:
            yield bloque
            bloque = []
    if bloque:
        yield bloque


def leer_bloques(ruta, formato, max_filas):
    """Itera bloques de filas como listas de dicts {encabezado: texto}. Lanza error si excede max_filas."""
    if "hoja" in formato:
        yield from _bloques_xlsx(formato, max_filas)
        return
    total = 0
    try:
        lector = pd.read_csv(
            ruta, sep=formato["sep"], encoding=formato["encoding"], dtype=str, keep_default_na=False,
            chunksize=TAMANO_BLOQUE, skipinitialspace=True, on_bad_lines="error", engine="python",
        )
        for bloque in lector:
            bloque.columns = [str(c).strip() for c in bloque.columns]
            total += len(bloque)
            if total > max_filas:
                raise _demasiadas_filas(max_filas)
            yield bloque.to_dict("records")
    except pd.errors.ParserError:
        raise DomainError("ARCHIVO_INVALIDO", "El CSV tiene filas con un número de columnas distinto al encabezado.") from None
    except UnicodeDecodeError:
        raise DomainError("CODIFICACION_INVALIDA", "El archivo debe estar codificado en UTF-8.") from None
