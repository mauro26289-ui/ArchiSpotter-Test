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
  splendor, audio, visitMinutes, …          (los que tenga)
```

Una ciudad que ningún país lista (Viena) solo aparece en la guía gastronómica.

## Cómo llega a la app

La app carga `preview/assets/data/content.js`, un paquete con todo `content/`, y
`preview/assets/js/content.js` lo convierte en lo que leen las pantallas. Después de cambiar algo acá:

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

Próximo paso: 4) carga por ciudad y descarga sin conexión.
