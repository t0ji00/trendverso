import fs from "fs"; import { geoMercator, geoPath } from "d3-geo"; import { feature } from "topojson-client";
const W = (r) => JSON.parse(fs.readFileSync(`node_modules/world-atlas/countries-${r}.json`));
const t50 = W("50m"), t10 = W("10m");
const f50 = feature(t50, t50.objects.countries).features, f10 = feature(t10, t10.objects.countries).features;
const proj = geoMercator().scale(5730).center([-70.5, 19]).translate([0, 0]);
const path = geoPath(proj).digits(1);
const DET = ["Dominican Rep.", "Haiti", "Cuba", "Jamaica", "Puerto Rico", "Bahamas"];
const out = [];
for (const f of f50) {
  if (DET.includes(f.properties.name)) continue;
  const [[x0, y0], [x1, y1]] = path.bounds(f);
  if (x1 < -6000 || x0 > 8500 || y1 < -5000 || y0 > 3500) continue;
  out.push({ n: f.properties.name, d: path(f) });
}
for (const f of f10) if (DET.includes(f.properties.name)) out.push({ n: f.properties.name, d: path(f) });
const p = (lon, lat) => proj([lon, lat]).map((v) => Math.round(v));
const puntos = { duarte: p(-70.9989, 19.0236), sd: p(-69.9312, 18.4861), maisi: p(-74.134, 20.244), stnicolas: p(-73.42, 19.81),
  isla: p(-70.6, 18.95), cuba: p(-79.5, 21.8), jamaica: p(-77.3, 18.1), pr: p(-66.5, 18.22),
  ny: p(-74.0, 40.7), mx: p(-99.13, 19.43), es: p(-3.7, 40.42), co: p(-74.07, 4.71), ve: p(-66.9, 10.5), mia: p(-80.19, 25.76), bos: p(-71.06, 42.36) };
fs.writeFileSync("public/f2/mapa.json", JSON.stringify({ paises: out, puntos }));
console.log(out.length, (fs.statSync("public/f2/mapa.json").size / 1e6).toFixed(2), "MB", puntos);
