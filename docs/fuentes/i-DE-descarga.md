# i-DE (R1-001) — cómo se descargan sus datos

i-DE es la distribuidora de Iberdrola y la mayor de España. Su dato no se baja como
el de las demás, y el camino tiene trampas que costaron encontrar. Queda escrito para
no volver a pagarlas.

## La web va detrás de Akamai Bot Manager

El HTML carga `https://www.i-de.es/akam/13/...`, que es Akamai Bot Manager. De ahí
salen los tres comportamientos que despistan:

- **Un navegador normal entra sin problema.** Riky entró y descargó el fichero mientras
  desde aquí veíamos 503. La web nunca estuvo caída.
- **Chrome headless recibe 503** aunque se le pongan todas las cabeceras. Playwright no
  sirve para esta fuente.
- **Martillear provoca bloqueo por IP.** Diez peticiones seguidas dejaron el Mac en 503
  permanente mientras la torre, con otra IP, seguía recibiendo 200. Esto se descubrió
  causándolo: no repetir.

Lo que sí funciona es `curl` con cabeceras completas de navegador, **espaciado**. Una
descarga al mes es exactamente el uso para el que esto vale.

## Los ficheros no están enlazados como CSV

No hay ningún `href` que acabe en `.csv` o `.xlsx`. Los ficheros cuelgan de rutas
Liferay sin extensión, escondidas dentro de un desplegable del HTML:

```
/documents/d/guest/2026_08_03_r1-001_generacion       -> XLSX  (250 KB)
/documents/d/guest/2026_08_03_r1-001_generacion-1-    -> CSV   (407 KB)
/documents/d/guest/2026_08_03_r1-001_generacion-2-    -> PDF   (mapa, 10 páginas)
```

**El sufijo `-1-` / `-2-` no significa nada.** Es un número de versión de Liferay y su
orden cambia de un mes a otro: en agosto el CSV era `-1-`, en septiembre de 2025 era
`-2-` y en mayo de 2026 era el enlace sin sufijo. Quien deduzca el formato del sufijo
acabará ingiriendo un PDF.

Lo que sí lo declara es el **icono que va dentro del enlace**:

```html
<a href=".../2026_08_03_r1-001_generacion-1-"><img src="/documents/d/guest/csv-svg"></a>
<a href=".../2026_08_03_r1-001_generacion"><img src="/documents/d/guest/xlsx-svg"></a>
```

Comprobado descargando tres meses con sufijos distintos: los tres salieron CSV, como
decía su icono.

**No usar HEAD.** Devuelve `text/html` en vez del tipo real del fichero, igual que en
REE devuelve 403. Con estos portales, siempre GET.

**El día del nombre varía cada mes** (`2026_08_03`, `2026_07_01`, `2025_09_09`), así que
la URL no es predecible: hay que leer la página índice y extraer el enlace del mes.

Índice: `https://www.i-de.es/conexion-red-electrica/produccion-energia/mapa-capacidad-acceso`

Trae el histórico completo desde 2025-09 hasta el mes en curso. Un mes aparece bajo
`r1-009` en lugar de `r1-001` (noviembre 2025): el grupo publica bajo varias razones
sociales y filtrar sólo por `r1-001` pierde ese mes.

## El mapa interactivo no aporta nada extra

Es una aplicación React (Material-UI) que monta en `<div id="root">` y pinta con
OpenLayers 6.4.3. Pinta los mismos puntos que trae el CSV; no hay detrás un servicio de
datos con más información que descubrir. La vía buena es el CSV, no el visor.

## Lo que trae el CSV, y por qué importa

`;` como separador, UTF-8 con BOM, CRLF, coma decimal. 2.989 filas en agosto de 2026.

```
Gestor de red;Provincia;Municipio;Coordenada UTM X;Coordenada UTM Y;Subestación;
Nivel de Tensión (kV);Capacidad disponible (MW);Capacidad comprometida por cuestiones
regulatorias;Capacidad ocupada (MW);Capacidad admitida y no resuelta (MW);
Posiciones ocupadas;Posiciones libres;Nudo Afección RdT;Nudo limitado por Scc;Nudo 0*;
Comentarios;Denominación del Punto de Conexión;Identificador del Punto de Conexión
```

Tres columnas cambian cómo hay que tratar esta fuente:

**`Identificador del Punto de Conexión`** — 2.989 valores, todos rellenos y todos
únicos. Es el identificador oficial de i-DE, el que usan en sus expedientes. No hay que
inventar ninguna clave para esta distribuidora: ya la publica ella.

**`Denominación del Punto de Conexión`** (`ST AIALA    30.000`) — el nombre real. La
columna `Subestación` **no es un nombre, es un código numérico** (`3102`, `3017`), y
1.065 códigos reparten las 2.989 posiciones. Esto explica por qué la reconciliación por
nombre casaba 2 de 2.989: estaba comparando nombres contra códigos.

**`Nudo Afección RdT`** (`AIALA 220`) — 178 nudos distintos, declarados por la propia
distribuidora. Es el enlace directo entre su red y la de transporte de REE, sin tener
que deducirlo por cercanía.

## Cuidado con las coordenadas

X va de 111.230 a 794.031. Un huso UTM válido no baja de ~166.000, así que **no todo
está en el mismo huso**, a diferencia de UFD, que declara huso 30 para toda España
aunque no aplique. Aquí el huso hay que deducirlo por provincia y comprobar que el punto
cae donde debe: dar por bueno el 30 para todo mete las coordenadas gallegas y baleares
en el sitio equivocado.
