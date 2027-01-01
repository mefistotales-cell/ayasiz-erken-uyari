# Cartografía de España Viva

Ejecutar desde la raíz con [uv](https://docs.astral.sh/uv/). El script declara las dependencias de Python y usa las ruedas de Rasterio y Pyogrio, sin requerir una instalación del sistema de GDAL. Solo escribe en `tools/bake/cache` y `public/geo`. Las descargas usan como máximo diez conexiones simultáneas y tres en el WMS. La caché conserva los originales y algunas geometrías y matrices derivadas. Para cambiar de versión de un producto o de límites, usar una caché nueva.

| Producto | Comando |
| --- | --- |
| Relieve de consulta | `uv run tools/bake/bake.py base` |
| Imagen de satélite | `uv run tools/bake/bake.py img` |
| Relieve de teselas | `uv run tools/bake/bake.py h` |
| Tierra, España y distancia al litoral | `uv run tools/bake/bake.py mask` |
| Límites provinciales | `uv run tools/bake/bake.py bordes` |
| Biomas y superficies | `uv run tools/bake/bake.py biomas` |
| Iluminación nocturna | `uv run tools/bake/bake.py night` |
| Créditos y licencias | `uv run tools/bake/bake.py fuentes` |
| Máscara y relieve de consulta a tamaño de web | `uv run tools/bake/bake.py web` |
| Todos los productos y comprobaciones (después hay que ejecutar `bathymetry.py` y `web`, ver «Profundidad del mar») | `uv run tools/bake/bake.py all` |
| Actualizar el índice del renderizador si cambia la cobertura | `node tools/manifest.mjs` |
| Comprobaciones y mosaicos de inspección | `uv run tools/bake/bake.py verify` |

Para generar primero la vista general, añadir `--max-zoom 7` a los comandos de imagen y relieve. Después se puede usar `--min-zoom 8` para el resto. Ejecutar los comandos de uno en uno.

## Convenciones y límites

- XYZ de 256 × 256 en Web Mercator, centros de píxel. Las teselas hasta z7 cubren el recuadro de mundo completo. Z8 cubre los dos recuadros regionales y los niveles superiores cubren España con un margen aproximado de 30 km. Los rásteres globales cubren exactamente `WORLD_BBOX` de `shared/contract.ts`, con el norte arriba y 4096 × 3597 píxeles, salvo la máscara (2048 × 1798) y el relieve de consulta (1024 × 899).
- Imágenes [EOxCloudless 2016](https://cloudless.eox.at/license-non-commercial), capa histórica `s2cloudless_3857`, CC BY 4.0. El orden de petición de WMTS es z/y/x. Se levanta la sombra y se reduce el exceso naranja con una misma función de color para todos los píxeles. Compresión WebP a calidad 82. Las fechas de captura y la estación varían dentro del mosaico.
- [Mapzen Terrain Tiles](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Las teselas de relieve se guardan en WebP RGB sin pérdidas, sin alfa, en metros enteros según `256 × R + G − 32768`, siempre con B igual a 0. Se suprimen batimetría y valores anómalos, y se conservan cotas terrestres hasta −10 m. El relieve de consulta proviene de z8 y conserva en su celda los máximos locales medidos por encima de 2200 m. Las cimas estrechas siguen sujetas al tamaño del píxel y al modelo original.
- El canal rojo de la máscara combina costas [GSHHG 2.3.7](https://www.soest.hawaii.edu/pwessel/gshhg/) con polígonos [IGN](https://api-features.ign.es/collections/administrativeunit), con sobremuestreo 3 × 3. El verde marca España y decae hacia fuera en unos 8 km. El azul se atenúa a lo largo de 120 km mar adentro. Las distancias se corrigen por latitud.
- Las 52 provincias se simplifican como una sola cobertura en ETRS89-LAEA a 400 m. Se verifican las fronteras compartidas antes y después de simplificar y se omiten fragmentos menores de 5 ha. Los territorios sin adscripción provincial del IGN se cuentan en la máscara de España y se excluyen del listado de provincias.
- Los biomas son una interpretación del [CORINE Land Cover 2018 del SCNE](https://servicios.idee.es/wms-inspire/ocupacion-suelo?service=WMS&request=GetCapabilities) según la leyenda del servicio, la altitud y regiones climáticas aproximadas. Un voto ponderado de 3 × 3 píxeles reduce puntos aislados. La laurisilva se estima por frondosas y bosque mixto en la franja húmeda. No es un inventario de especies. Los 13 índices y colores proceden del contrato. Las áreas estimadas integran la superficie de cada celda sobre el elipsoide WGS84. El índice 0 queda excluido.
- Las luces se extraen de [NASA Black Marble 2016](https://science.nasa.gov/svs/black-marble-2016/) mediante el contraste cálido y el umbral del fondo azulado. Intensidad visual relativa en WebP, sin unidades radiométricas.
- La interfaz debe mostrar los créditos completos de `fuentes.json`, incluido el texto de atribución de EOX. Conservar `GSHHG.txt` junto a los derivados. La edición de EOX de 2016 lleva condiciones distintas a las posteriores. Consultar también la [política de NASA](https://science.nasa.gov/earth/faq/) y las [condiciones de CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Control de calidad

`verify` comprueba la cobertura y el índice del renderizador si existe, la codificación de todas las teselas, las dimensiones globales, los límites del mapa de biomas y la suma de superficies. Compara los saltos de luminancia en bordes y en píxeles adyacentes. Imprime la cota del píxel de consulta y, para cada zoom, la del píxel de origen y el máximo de su entorno de 5 × 5. Guarda en la caché los mosaicos `grade-*.jpg`, el panel regional `samples.jpg`, la máscara `mask.webp`, las luces `lights.png` y las vistas `biomas.jpg` y `canarias.png`.

## Profundidad del mar

Tras hornear `mask`, ejecuta `uv run tools/bake/bathymetry.py` (sustituye el canal B por profundidad real) y después `uv run tools/bake/bake.py web`, que deja en `public/geo` la máscara y el relieve lejano a la mitad de tamaño. Las originales se quedan en `tools/bake/cache`.
