/* From the per-city content (content/) back to the structures the app reads today: one object per kind of
   data, keyed by the Spanish name of the city or monument (or "country|City"). check.mjs compares this with the
   live app to prove the content holds everything; in step 2 the app itself will use it.
   Content of a city (content/<country>/<city>.json):
     {id, country, names:{es,en,it}, listPhoto, cover, caption:{es,en,it}, guide, food, foodCatalog, foodPlaces,
      climate, hotelPrices, provisionalSeason, measuredSeason,
      monuments:[{id, names:{es,en,it}, listPhoto, meta:{es,en,it}, coordinates, official, editorial, practical,
                  visitMinutes, photos, ownPhotos, photoTitle, splendor, audio:{id, recent}}]}
   Fields a city or monument does not have are left out. */
export const LANGS = ['es', 'en', 'it'];
const three = o => LANGS.map(l => o[l]);

/** countries: content/countries.json; cities: every content/<country>/<city>.json (any order); routes: content/routes.json.
    countries.json: {countries:[{code, names, intro, cover, cities:[city ids, in list order]}], listOrder:[codes]}.
    A city that no country lists (Vienna, food guide only) still gives its city data. */
export function toLegacy(countries, cities, routes) {
  const s = {countryNames: {}, countryIntros: {}, countryCovers: {}, countryCitySamples: {}, editorial: {}, practical: {},
    photoPairs: {}, ownPhotos: {}, meta: {}, coordinates: {}, official: {}, cityGuides: {}, cityFood: {}, cityCovers: {},
    climate: {}, foodCatalog: {}, foodPlaces: {}, splendor: {}, audioIds: {}, newAudioIds: {}, photoTitles: {},
    captions: {}, hotelPrices: {}, provisionalSeason: {}, measuredSeason: {}, visitMinutes: {}};
  const put = (target, k, v) => { if (v !== undefined) s[target][k] = v; };
  const byId = new Map();
  for (const c of cities) {
    if (byId.has(c.id)) throw new Error(`two content files for ${c.id}`);
    byId.set(c.id, c);
    const name = c.names.es, key = c.country + '|' + name;
    put('cityCovers', name, c.cover); put('cityGuides', name, c.guide); put('cityFood', name, c.food);
    put('captions', name, c.caption && three(c.caption));
    put('climate', key, c.climate); put('foodCatalog', key, c.foodCatalog); put('foodPlaces', key, c.foodPlaces);
    put('hotelPrices', key, c.hotelPrices); put('provisionalSeason', key, c.provisionalSeason); put('measuredSeason', key, c.measuredSeason);
    for (const m of c.monuments || []) {
      const n = m.names.es;
      put('editorial', n, m.editorial); put('practical', n, m.practical); put('photoPairs', n, m.photos);
      put('ownPhotos', n, m.ownPhotos); put('meta', n, m.meta && [three(m.meta)]); put('coordinates', n, m.coordinates);
      put('official', n, m.official); put('splendor', n, m.splendor); put('photoTitles', n, m.photoTitle);
      put('visitMinutes', key + '|' + n, m.visitMinutes);
      if (m.audio) { s.audioIds[n] = m.audio.id; if (m.audio.recent) s.newAudioIds[m.audio.id] = true; }
    }
  }
  const countryOf = new Map(countries.countries.map(c => [c.code, c]));
  for (const country of countries.countries) {
    const cc = country.code;
    put('countryNames', cc, country.names && three(country.names));
    put('countryIntros', cc, country.intro && three(country.intro));
    put('countryCovers', cc, country.cover);
  }
  for (const cc of countries.listOrder) {
    s.countryCitySamples[cc] = countryOf.get(cc).cities.map(id => {
      const c = byId.get(id);
      if (!c) throw new Error(`countries.json lists ${id}, which has no content file`);
      return [...three(c.names), c.listPhoto ?? '', c.monuments.map(m => [...three(m.names), m.listPhoto ?? ''])];
    });
  }
  // routes go across cities: kept as they are (their stops name monuments in Spanish)
  s.routes = routes;
  return s;
}
