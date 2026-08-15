"""Traducción de las filas de un CSV a entidades del dominio.

Cada distribuidora aporta solo su mapeo declarativo. La lógica es común, así que
añadir una distribuidora nueva es añadir una entrada a MAPEOS.
"""

import re
from dataclasses import dataclass, field

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.csv_distribuidora import numero
from grid_core.ingesta.husos import deducir_huso


@dataclass
class Mapeo:
    """Qué columna normalizada corresponde a cada campo, para una distribuidora."""

    gestor: str
    codigo: str
    nombre: str
    provincia: str
    municipio: str
    tension: str
    utm_x: str
    utm_y: str
    disponible: str
    ocupada: str
    comprometida: str
    pendientes: str
    nudo_rdt: str | None = None
    ccaa: str | None = None
    # Identificador y nombre de la posición dentro de la subestación, cuando la
    # distribuidora los publica. Sin ellos, dos posiciones al mismo nivel de tensión son
    # indistinguibles y una pisa a la otra.
    posicion: str | None = None
    posicion_nombre: str | None = None
    posiciones_ocupadas: str | None = None
    posiciones_libres: str | None = None
    viabilidad_fisica: str | None = None
    estado_nudo: str | None = None
    nudo_cero: str | None = None
    limitado_scc: str | None = None


MAPEOS = {
    ("R1-299", "gen"): Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia_2",  # la primera "Provincia" es el código INE
        municipio="municipio_2",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
        nudo_rdt="nudo_afeccion_rdt",
        ccaa="comunidad_autonoma",
        posiciones_ocupadas="posiciones_ocupadas",
        posiciones_libres="posiciones_libres",
        nudo_cero="nudo_0",
        estado_nudo="comentarios",
        limitado_scc="nudo_limitado_por_scc",
    ),
    ("R1-299", "dem"): Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia_2",
        municipio="municipio_2",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="capacidad_firme_disponible_mw",
        ocupada="capacidad_de_acceso_firme_de_demanda_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_de_acceso_firme_admitida_y_no_evaluada_mw",
        nudo_rdt=None,  # el fichero de demanda de e-distribución no lo trae
        ccaa="comunidad_autonoma",
        posiciones_ocupadas="posiciones_ocupadas",
        posiciones_libres="posiciones_libres",
        nudo_cero="nudo_0",
        estado_nudo="comentarios",
    ),
    # i-DE publica con el mismo formato de la circular que e-distribución (verificado
    # sobre su CSV de diciembre de 2025, que sí llegamos a tener).
    ("R1-001", "gen"): Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="denominacion_del_punto_de_conexion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
        nudo_rdt="nudo_afeccion_rdt",
        posicion="identificador_del_punto_de_conexion",
        posicion_nombre="denominacion_del_punto_de_conexion",
        posiciones_ocupadas="posiciones_ocupadas",
        posiciones_libres="posiciones_libres",
        nudo_cero="nudo_0",
        estado_nudo="comentarios",
        limitado_scc="nudo_limitado_por_scc",
    ),
    ("R1-001", "dem"): Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="denominacion_del_punto_de_conexion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="capacidad_firme_disponible_mw",
        ocupada="capacidad_de_acceso_firme_de_demanda_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_de_acceso_firme_admitida_y_no_evaluada_mw",
        # Su fichero de demanda trae las mismas dos columnas de punto de conexión que el
        # de generación (verificado sobre el CSV de agosto de 2026, 3.019 filas), pero no
        # el nudo de afección ni el límite por cortocircuito.
        posicion="identificador_del_punto_de_conexion",
        posicion_nombre="denominacion_del_punto_de_conexion",
        posiciones_ocupadas="posiciones_ocupadas",
        posiciones_libres="posiciones_libres",
        nudo_cero="nudo_0",
        estado_nudo="comentarios",
    ),
    ("R1-002", "gen"): Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
        nudo_rdt="nudo_afeccion_rdt",
        posiciones_ocupadas="posiciones_ocupadas",
        posiciones_libres="posiciones_libres",
        nudo_cero="nudo_0",
        estado_nudo="comentarios",
        limitado_scc="nudo_limitado_por_scc",
        viabilidad_fisica="viabilidad_fisica_para_la_conexion",
    ),
    ("R1-002", "dem"): Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="capacidad_firme_disponible_mw",
        ocupada="capacidad_de_acceso_firme_de_demanda_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_firme_admitida_y_no_evaluada_mw",
        nudo_rdt="nudo_afeccion_rdt",
        posiciones_ocupadas="posiciones_ocupadas",
        posiciones_libres="posiciones_libres",
        nudo_cero="nudo_0",
        estado_nudo="comentarios",
    ),
    # El servicio público de la CNMC (ver grid_core.ingesta.cnmc). Cubre lo que no
    # publican i-DE, Viesgo y E-Redes. OJO: 'subestacion' es el NOMBRE, no el código;
    # aquí codigo y nombre apuntan al mismo campo, y el id que sale de esto no coincide
    # con el que ya tenemos (R1299_AGUADULC_66 en vez de R1299_58038225_66) a propósito.
    # Es la reconciliación por nombre la que los empareja, no este mapeo.
    ("CNMC", "gen"): Mapeo(
        gestor="gestor_red",
        codigo="subestacion",
        nombre="subestacion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_tension",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="cap_disponible",
        ocupada="cap_ocupada",
        comprometida="cap_comprometida",
        pendientes="cap_admitida_no_resuelta",
        nudo_rdt="nudo_afeccion_rdt",
        nudo_cero="nudo_0",
        limitado_scc="nudo_limitado_scc",
    ),
    ("CNMC", "dem"): Mapeo(
        gestor="gestor_red",
        codigo="subestacion",
        nombre="subestacion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_tension",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        disponible="cap_disponible",
        ocupada="cap_ocupada",
        comprometida="cap_comprometida",
        pendientes="cap_admitida_no_resuelta",
        nudo_rdt="nudo_afeccion_rdt",
        nudo_cero="nudo_0",
        limitado_scc="nudo_limitado_scc",
    ),
}


@dataclass
class LoteIngesta:
    subestaciones: list[Subestacion] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    sin_ubicar: int = 0
    sin_codigo: int = 0


def _limpiar_ccaa(valor: str | None) -> str | None:
    """El fichero de e-distribución trae '01 - Andalucía'."""
    if not valor:
        return None
    return re.sub(r"^\s*\d+\s*-\s*", "", valor).strip() or None


def identificador(gestor: str, codigo: str, tension: float | None = None) -> str:
    """R1-299 + 58038225 + 66 kV → R1299_58038225_66.

    La tensión forma parte de la identidad, no es un atributo. Una misma subestación
    tiene posiciones a distintos niveles (AGUADULC existe a 20 kV y a 66 kV con el
    mismo código) y cada una tiene su propia capacidad. Sin la tensión en la clave,
    una sobrescribiría a la otra en silencio: afectaría a 5.173 de las 5.725
    subestaciones del master.

    Es además el formato que ya usaba el master, así que las claves casan directamente.
    """
    base = f"{gestor.replace('-', '')}_{codigo}"
    if tension is None:
        return base
    return f"{base}_{int(round(float(tension)))}"


def _entero(valor) -> int | None:
    numerico = numero(valor)
    return int(numerico) if numerico is not None else None


def _bandera(valor) -> bool | None:
    """'1' → True, '0' → False, vacío → None (que no es lo mismo que False)."""
    texto = (valor or "").strip()
    if not texto:
        return None
    return texto not in ("0", "0.0", "no", "No", "NO")


def _campo(fila: dict, columna: str | None) -> str | None:
    if not columna:
        return None
    return (fila.get(columna) or "").strip() or None


def filas_a_dominio(filas: list[dict], mapeo: Mapeo, periodo: str, servicio: str) -> LoteIngesta:
    lote = LoteIngesta()

    for fila in filas:
        gestor = (fila.get(mapeo.gestor) or "").strip()
        codigo = (fila.get(mapeo.codigo) or "").strip()
        if not gestor or not codigo:
            lote.sin_codigo += 1
            continue

        tension = numero(fila.get(mapeo.tension))
        sub_id = identificador(gestor, codigo, tension)
        provincia = (fila.get(mapeo.provincia) or "").strip() or None

        huso, lon, lat = deducir_huso(
            numero(fila.get(mapeo.utm_x)), numero(fila.get(mapeo.utm_y)), provincia
        )
        if huso is None:
            lote.sin_ubicar += 1

        lote.subestaciones.append(
            Subestacion(
                id=sub_id,
                distribuidora=gestor,
                codigo=codigo,
                nombre=(fila.get(mapeo.nombre) or "").strip() or sub_id,
                tension_kv=tension,
                municipio=(fila.get(mapeo.municipio) or "").strip() or None,
                provincia=provincia,
                ccaa=_limpiar_ccaa(fila.get(mapeo.ccaa)) if mapeo.ccaa else None,
                nudo_rdt_declarado=(
                    (fila.get(mapeo.nudo_rdt) or "").strip() or None
                    if mapeo.nudo_rdt
                    else None
                ),
                lat=lat,
                lon=lon,
                utm_x=numero(fila.get(mapeo.utm_x)),
                utm_y=numero(fila.get(mapeo.utm_y)),
                huso_utm=huso,
            )
        )

        lote.capacidades.append(
            Capacidad(
                entidad_id=sub_id,
                entidad_tipo="rdd",
                periodo=periodo,
                servicio=servicio,
                posicion=_campo(fila, mapeo.posicion) or "",
                posicion_nombre=_campo(fila, mapeo.posicion_nombre),
                disponible_mw=numero(fila.get(mapeo.disponible)),
                ocupada_mw=numero(fila.get(mapeo.ocupada)),
                comprometida_mw=numero(fila.get(mapeo.comprometida)),
                pendientes_mw=numero(fila.get(mapeo.pendientes)),
                posiciones_ocupadas=_entero(_campo(fila, mapeo.posiciones_ocupadas)),
                posiciones_libres=_entero(_campo(fila, mapeo.posiciones_libres)),
                viabilidad_fisica=_campo(fila, mapeo.viabilidad_fisica),
                estado_nudo=_campo(fila, mapeo.estado_nudo),
                nudo_cero=_bandera(_campo(fila, mapeo.nudo_cero)),
                limitado_scc=_bandera(_campo(fila, mapeo.limitado_scc)),
            )
        )

    return lote
