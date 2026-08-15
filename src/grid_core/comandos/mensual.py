"""El ciclo mensual completo: descargar todo, comparar y contar qué ha cambiado.

Esto es lo que convierte grid-core en un sistema que avisa en lugar de una herramienta
que hay que recordar usar. Se ejecuta una vez al mes: baja lo que hayan publicado REE y
las distribuidoras, lo carga, compara con el mes anterior y redacta un boletín.

El boletín informa, no decide: un nudo que abre capacidad pero está en concurso aparece
igual, con su etiqueta, porque quien sabe si eso le sirve o no es el desarrollador.
"""

from dataclasses import dataclass, field

from grid_core.analisis.diff import Cambio


@dataclass
class Boletin:
    periodo: str
    cambios: list[Cambio] = field(default_factory=list)
    fuentes_sin_comparacion: set[str] = field(default_factory=set)
    incidencias: list[str] = field(default_factory=list)

    @property
    def hay_novedades(self) -> bool:
        return bool(self.cambios)

    def de(self, red: str, tipo: str) -> list[Cambio]:
        return [c for c in self.cambios if c.red == red and c.tipo == tipo]


def _linea(cambio: Cambio) -> str:
    donde = cambio.ccaa or cambio.provincia or ""
    tension = f"{cambio.tension_kv:.0f} kV" if cambio.tension_kv else ""
    texto = (
        f"  {str(cambio.nombre)[:26]:26} {str(donde)[:20]:20} {tension:>8}"
        f"  {cambio.variacion_mw:+8.0f} MW"
    )

    pegas = []
    if cambio.estado_nudo:
        pegas.append(cambio.estado_nudo[:60])
    if cambio.viabilidad_fisica:
        pegas.append("sin viabilidad física para posición nueva")
    if pegas:
        texto += "\n" + " " * 6 + "· " + "\n      · ".join(pegas)
    return texto


def redactar_boletin(boletin: Boletin, tope: int = 12) -> str:
    """El boletín en texto, listo para leer o enviar."""
    lineas = [f"Capacidad de red · {boletin.periodo}", "=" * 52, ""]

    if not boletin.hay_novedades:
        lineas.append("Sin cambios reseñables respecto al mes anterior.")
    else:
        for red, titulo in (("transporte", "RED DE TRANSPORTE"), ("distribucion", "DISTRIBUCIÓN")):
            abre = boletin.de(red, "abre") + boletin.de(red, "nueva")
            cierra = boletin.de(red, "cierra") + boletin.de(red, "desaparece")
            if not abre and not cierra:
                continue

            lineas.append(f"{titulo}")
            lineas.append("-" * 52)
            if abre:
                lineas.append(f"Abren capacidad ({len(abre)}):")
                lineas += [_linea(c) for c in abre[:tope]]
                if len(abre) > tope:
                    lineas.append(f"  ... y {len(abre) - tope} más")
            if cierra:
                lineas.append(f"Pierden capacidad ({len(cierra)}):")
                lineas += [_linea(c) for c in cierra[:tope]]
                if len(cierra) > tope:
                    lineas.append(f"  ... y {len(cierra) - tope} más")
            lineas.append("")

    if boletin.fuentes_sin_comparacion:
        lineas.append("")
        lineas.append(
            "AVISO: su red no pudo compararse porque le falta el dato de alguno de los "
            "dos meses: " + ", ".join(sorted(boletin.fuentes_sin_comparacion))
        )

    for incidencia in boletin.incidencias:
        lineas.append(f"AVISO: {incidencia}")

    return "\n".join(lineas)


def ciclo_mensual(conn, periodo: str | None = None, umbral_mw: float = 5.0) -> Boletin:
    """Descarga lo publicado, lo carga y redacta el boletín del mes.

    Cada fuente que falle se anota como incidencia y no corta el resto: que i-DE tenga
    la web caída no puede impedir que se cargue REE.
    """
    from grid_core.analisis.diff import (
        comparar_distribucion,
        comparar_transporte,
        fuentes_sin_comparacion,
    )
    from grid_core.comandos.ingerir import ingerir_fuente
    from grid_core.comandos.transporte import ingerir_transporte, periodos_publicados
    from grid_core.ingesta.fuentes import FUENTES

    incidencias: list[str] = []

    for codigo in FUENTES:
        try:
            for resumen in ingerir_fuente(conn, codigo):
                if resumen.estado not in ("ok", "ya_cargado"):
                    incidencias.append(
                        f"{codigo} {resumen.servicio}: {resumen.estado}"
                        + (f" ({resumen.incidencias[0]})" if resumen.incidencias else "")
                    )
        except Exception as error:  # una fuente rota no puede tumbar el ciclo entero
            incidencias.append(f"{codigo}: {type(error).__name__} {error}")

    try:
        objetivo = periodo or max(periodos_publicados())
        resumen_rdt = ingerir_transporte(conn, objetivo)
        if resumen_rdt.estado not in ("ok", "ya_cargado"):
            incidencias.append(f"REE: {resumen_rdt.estado} {resumen_rdt.detalle}")
    except Exception as error:
        incidencias.append(f"REE: {type(error).__name__} {error}")
        objetivo = periodo or ""

    if not objetivo:
        return Boletin(periodo="?", incidencias=incidencias)

    anterior = _periodo_anterior(objetivo)
    cambios = comparar_distribucion(conn, anterior, objetivo, umbral_mw=umbral_mw)
    cambios += comparar_transporte(conn, anterior, objetivo, umbral_mw=umbral_mw)

    return Boletin(
        periodo=objetivo,
        cambios=sorted(cambios, key=lambda c: -abs(c.variacion_mw or 0)),
        fuentes_sin_comparacion=fuentes_sin_comparacion(conn, anterior, objetivo),
        incidencias=incidencias,
    )


def _periodo_anterior(periodo: str) -> str:
    anio, mes = (int(x) for x in periodo.split("-"))
    mes -= 1
    if mes == 0:
        mes, anio = 12, anio - 1
    return f"{anio:04d}-{mes:02d}"
