import React from "react";
import { Check, Mic, MicOff } from "lucide-react";
import type { Voz } from "../api";

/** Marcas con narrador: en estas se elige con voz o sin voz. */
export const ELIGE_VOZ = ["facebook", "youtube", "instagram"];
export const VOCES: { id: Voz; nombre: string; detalle: string }[] = [
  { id: "con", nombre: "Con voz", detalle: "Narrador y subtítulos" },
  { id: "sin", nombre: "Sin voz", detalle: "Frases en pantalla y música" },
];

export const VozSelector: React.FC<{ value: Voz; onChange: (v: Voz) => void; name: string }> = ({ value, onChange, name }) => (
  <fieldset>
    <legend className="block text-xs text-zinc-400 mb-1">¿Con voz o sin voz?</legend>
    <div className="grid grid-cols-2 gap-2">
      {VOCES.map((v) => (
        <label
          key={v.id}
          className={`min-h-11 min-w-0 cursor-pointer rounded-xl border px-3 py-2 has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-violet-300 ${
            value === v.id ? "bg-violet-500/25 border-violet-400/60 text-violet-100" : "bg-black/40 border-white/15 text-zinc-300"
          }`}
        >
          <input type="radio" name={name} value={v.id} checked={value === v.id} onChange={() => onChange(v.id)} className="sr-only" />
          <span className="flex items-center gap-1.5 text-sm font-semibold">
            {v.id === "con" ? <Mic className="w-4 h-4 shrink-0" aria-hidden="true" /> : <MicOff className="w-4 h-4 shrink-0" aria-hidden="true" />}
            {v.nombre}
            {value === v.id && <Check className="w-4 h-4 shrink-0 ml-auto" aria-hidden="true" />}
          </span>
          <span className="block text-xs text-zinc-400 mt-0.5">{v.detalle}</span>
        </label>
      ))}
    </div>
  </fieldset>
);
