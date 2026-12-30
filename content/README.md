# Contenido por ciudad

**Esta carpeta es la fuente de todo el contenido de viaje de la app.** Un archivo por ciudad con todo lo
que la app muestra de ella: `content/<país>/<ciudad>.json` (por ejemplo `content/it/roma.json`). Además:

- `countries.json`: países (nombres, texto, portada, foto de tarjeta) y el orden de sus ciudades.
- `routes.json`: rutas de Historia y patrimonio, que cruzan ciudades.

## Formato de una ciudad

```
id           "it/roma"                  país/ciudad, sin acentos
names        {es, en, it}
cover, caption, guide, food, foodCatalog, foodPlaces, climate, hotelPrices, …   (los que tenga)
guideBy      "city-bot" o "manual" si la guía la escribió el bot o se agregó a mano (sin marca: escrita a mano)
secrets      Rincones secretos: lugares poco conocidos de la ciudad, con id, names, text (es/en/it), coordinates y
             source (la página que respalda cada dato; verificados con studio/wiki_extracts.py). Van al archivo de detalles.
foodBy       lo mismo para la guía gastronómica
monuments    lista, en el orden de la app; cada monumento:
  id           "coliseo"
  names        {es, en, it}
  meta         subtítulo {es, en, it}
  coordinates  [lat, lon]
  official     web oficial (solo si está verificada)
  editorial    historia, curiosidad, arquitectura, fuentes
  practical    "Antes de ir"
  photos       fotos con autor y licencia
  ownPhotos    fotos propias de Dimmi ({url, artist, at}: at = lugar en la galería)
  by           "city-bot" o "manual" (sin marca: escrito a mano)
  highlights   Imperdibles de un museo: obras con id, names, by (autor · fecha), text y photo (local, con autor,
               licencia y ficha de Wikidata). Se buscan con studio/highlight_photos.py (flujo Highlight photos)
  splendor, audio, visitMinutes, …          (los que tenga)
```

Una ciudad que ningún país lista (Viena) solo aparece en la guía gastronómica.

## Cómo llega a la app

`scripts/content/build.mjs` arma lo que carga la app:

- `preview/assets/data/content.js`: todo lo que necesitan las listas, el mapa, el buscador, el planificador y la
  guía gastronómica. Se carga al abrir la app.
- `preview/assets/data/cities/<país>-<ciudad>.js`: los textos largos de cada ciudad (la guía de la ciudad, y la
  historia y la info práctica de cada monumento). Se piden al abrir la ciudad o uno de sus monumentos; el teléfono
  los guarda después, y el botón "Usar sin conexión" de cada ciudad guarda además las fotos de sus monumentos.

`preview/assets/js/content.js` convierte todo esto en lo que leen las pantallas. Después de cambiar algo acá:

```bash
node scripts/content/build.mjs       # rearma el paquete y su versión en index.html
node scripts/content/check.mjs       # reglas + que el paquete esté al día
```

La integración continua falla si el paquete no está al día. Los programas de `studio/` (bot de ciudades,
fotos de monumentos, portadas, fotos propias, fotos de platos) y `scripts/food-coordinates.mjs` escriben
directamente acá y rearman el paquete solos.

## Lo que guarda cada teléfono

Favoritos, Mi viaje y el itinerario se guardan con los ids: `it/roma/coliseo`, ciudad `it/roma`. Si cambia el
nombre de un monumento, nadie pierde lo guardado; pero **un id no se cambia nunca** (si hace falta, hay que
convertir lo guardado en `preview/assets/js/storage.js`). Lo que guardaban las versiones anteriores, por nombre,
se convierte solo la primera vez que se abre la app.

Los textos en español tutean: `check.mjs` falla si encuentra voseo.


## Fotos propias

Las fotos guardadas en la app (`preview/assets/photos`, `preview/assets/images`) no pasan de 1600 px ni de
450 KB (700 KB en WebP). Para achicar las que se agreguen: `python3 scripts/optimize-photos.py`, que las pasa a
WebP sin metadatos y actualiza las referencias. La auditoría falla si queda alguna más pesada.

## Temas

`themes.json` lista los temas (UNESCO, Romanos, Castillos y fortalezas…): id, nombre en es/en/it y las palabras con
las que el buscador los encuentra. Cada monumento lleva sus temas en `tags` (`["unesco", "romans"]`) y cada ruta en
`themes`. Tocar un tema (en el buscador, en el mapa o en la ficha de un monumento) deja en el mapa solo sus
monumentos. Solo se marca UNESCO cuando el monumento está dentro de un sitio inscrito. `check.mjs` falla si un
monumento o una ruta usa un tema que no está en `themes.json`.
