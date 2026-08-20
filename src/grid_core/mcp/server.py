"""El conector MCP: lo que sabe grid-core, al alcance de la IA de cualquiera.

Esta capa solo traduce. Recibe una llamada por el protocolo MCP, comprueba que los
argumentos son posibles, se la pasa a la capa 2 y devuelve su JSON tal cual. No consulta
la base, no calcula nada y no interpreta lo que devuelve. Si aquí apareciera una consulta
SQL, o una regla sobre potencias, o un recorte de la respuesta, estaría en el sitio
equivocado: eso vive en el núcleo, y la capa 2 lo sirve.

La capa 2 entra por el constructor (`crear_servidor(api=...)`) en vez de importarse arriba
del todo. Así los tests pueden montar el servidor entero contra un doble, sin base de
datos, y la traducción se prueba por lo que es. La importación de verdad ocurre al
arrancar, no al importar este módulo.

Las descripciones de las tools están escritas para que las lea un modelo que tiene que
decidir CUÁNDO usarlas, no para documentar la implementación.
"""

from typing import Any

from mcp.server.mcpserver import MCPServer

NOMBRE = "grid-core"

INSTRUCCIONES = """Datos de la red eléctrica española y del desarrollo de proyectos
renovables en España: capacidad de acceso por nudo, restricciones territoriales,
tramitación por comunidad autónoma y fichas de parcela catastral.

Cada respuesta lleva un bloque `cobertura`. Cuando dice que las capas territoriales no se
han consultado, una lista vacía de restricciones significa QUE NO SE HA MIRADO, y no que
el emplazamiento esté libre. No conviertas lo segundo en lo primero al resumir."""


def _validar_punto(lat: float, lon: float) -> None:
    if not -90.0 <= lat <= 90.0:
        raise ValueError(f"Latitud fuera de rango: {lat}. Debe estar entre -90 y 90.")
    if not -180.0 <= lon <= 180.0:
        raise ValueError(f"Longitud fuera de rango: {lon}. Debe estar entre -180 y 180.")


def _validar_potencia(potencia_mw: float | None) -> None:
    if potencia_mw is not None and potencia_mw <= 0:
        raise ValueError(f"Potencia inválida: {potencia_mw} MW. Debe ser mayor que cero.")


def crear_servidor(api: Any = None) -> MCPServer:
    """Monta el servidor con sus cuatro tools sobre la capa 2 que se le dé.

    Sin argumento coge la de verdad, `grid_core.api.consultas`.
    """
    if api is None:
        from grid_core.api import consultas as api

    servidor = MCPServer(name=NOMBRE, instructions=INSTRUCCIONES, version="0.1.0")

    @servidor.tool(
        description=(
            "Qué red eléctrica hay alrededor de un punto del mapa: nudos y subestaciones "
            "alcanzables, con la capacidad libre de cada uno para generación, demanda y "
            "almacenamiento en el último periodo publicado. Úsala cuando alguien pregunte "
            "si hay red donde tiene un terreno, cuántos MW caben cerca, o dónde conectar."
        )
    )
    def red_cerca_de(lat: float, lon: float, radio_km: float = 5.0) -> dict:
        _validar_punto(lat, lon)
        if radio_km <= 0:
            raise ValueError(f"Radio inválido: {radio_km} km. Debe ser mayor que cero.")
        return api.red_cerca_de(lat=lat, lon=lon, radio_km=radio_km)

    @servidor.tool(
        description=(
            "El expediente completo de un emplazamiento concreto para una tecnología y "
            "una potencia: capacidad de acceso, restricciones territoriales que le tocan, "
            "dictamen jurídico, superficie realmente implantable y potencia instalable. "
            "Úsala cuando haya que decidir si un sitio sirve para un proyecto, no solo si "
            "hay red cerca. La potencia es opcional: sin ella contesta cuánto cabe, y con "
            "ella contesta además si eso que se quiere poner encaja."
        )
    )
    def evaluar_punto(
        lat: float, lon: float, tecnologia: str, potencia_mw: float | None = None
    ) -> dict:
        _validar_punto(lat, lon)
        _validar_potencia(potencia_mw)
        return api.evaluar_punto(
            lat=lat, lon=lon, tecnologia=tecnologia, potencia_mw=potencia_mw
        )

    @servidor.tool(
        description=(
            "El camino administrativo hasta poder construir (Ready-to-Build) en una "
            "comunidad autónoma: hitos en orden, quién resuelve cada uno, plazos, topes "
            "de caducidad y condiciones que pueden bloquear el proyecto. Úsala cuando "
            "pregunten qué permisos hacen falta, cuánto se tarda o qué exige una "
            "comunidad en concreto. La potencia es opcional: el camino es el mismo para "
            "cualquier tamaño, pero las condiciones dependen de cuánto se quiera poner. "
            "La tensión de conexión en kV también es opcional y conviene darla si se "
            "sabe: por encima del umbral de transporte el procedimiento lo resuelve el "
            "operador del sistema, con hitos y plazos distintos a los de distribución."
        )
    )
    def tramitacion_de(
        comunidad: str,
        tecnologia: str,
        potencia_mw: float | None = None,
        tension_kv: float | None = None,
    ) -> dict:
        _validar_potencia(potencia_mw)
        if tension_kv is not None and tension_kv <= 0:
            raise ValueError(f"Tensión inválida: {tension_kv} kV. Debe ser mayor que cero.")
        return api.tramitacion_de(
            comunidad=comunidad,
            tecnologia=tecnologia,
            potencia_mw=potencia_mw,
            tension_kv=tension_kv,
        )

    @servidor.tool(
        description=(
            "Qué se sabe de una parcela por su referencia catastral: el edificio y su "
            "cubierta, las restricciones que la afectan y la superficie que queda "
            "aprovechable. Úsala para autoconsumo en cubierta o cuando la pregunta venga "
            "con una referencia catastral en vez de con coordenadas."
        )
    )
    def ficha_de_parcela(referencia_catastral: str) -> dict:
        if not referencia_catastral.strip():
            raise ValueError("Falta la referencia catastral.")
        return api.ficha_de_parcela(referencia_catastral=referencia_catastral)

    return servidor


def main() -> None:
    """Arranca el conector por stdio, que es como lo lanza el cliente de la IA."""
    crear_servidor().run(transport="stdio")


if __name__ == "__main__":
    main()
