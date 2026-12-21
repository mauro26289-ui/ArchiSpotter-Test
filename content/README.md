# Contenido por ciudad

Un archivo por ciudad con todo lo que la app muestra de ella: `content/<país>/<ciudad>.json`
(por ejemplo `content/it/roma.json`). Además:

- `countries.json`: países (nombres, texto, portada) y el orden de sus ciudades.
- `routes.json`: rutas de Historia y patrimonio, que cruzan ciudades.

## Formato de una ciudad

```
id           "it/roma"                  país/ciudad, sin acentos
names        {es, en, it}
cover, caption, guide, food, foodCatalog, foodPlaces, climate, hotelPrices, …   (los que tenga)
monuments    lista, en el orden de la app; cada monumento:
  id           "coliseo"
  names        {es, en, it}
  meta         subtítulo {es, en, it}
  coordinates  [lat, lon]
  official     web oficial (solo si está verificada)
  editorial    historia, curiosidad, arquitectura, fuentes
  practical    "Antes de ir"
  photos       fotos con autor y licencia
  splendor, audio, visitMinutes, …          (los que tenga)
```

## Estado: paso 1 de 4

La app todavía lee sus archivos de siempre (`preview/assets/data/…`). Esta carpeta se genera desde ellos:

```bash
node scripts/content/extract.mjs     # vuelve a escribir content/ desde la app
node scripts/content/check.mjs       # reglas + compara content/ con la app, campo por campo
node scripts/content/build.mjs       # genera índice y archivos por ciudad (dist/content), con tamaños
```

Si cambias un dato de la app, vuelve a correr `extract.mjs`: la integración continua falla si
`content/` y la app no coinciden.

Próximos pasos: 2) la app lee este formato; 3) favoritos y viaje pasan a usar los ids;
4) carga por ciudad y descarga sin conexión, y `content/` pasa a ser la fuente única.
