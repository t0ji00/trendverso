import React, { useEffect, useState } from "react";
import { CheckCircle2, FileText, Save, Terminal, Wrench, XCircle } from "lucide-react";
import { api } from "../api";
import type { HealthData } from "../types";

interface Props {
  health: HealthData | null;
  onNotify: (msg: string) => void;
}

export const BrandToolsView: React.FC<Props> = ({ health, onNotify }) => {
  const [files, setFiles] = useState<Array<{ key: string; label: string; desc: string }>>([]);
  const [activeKey, setActiveKey] = useState("pipeline");
  const [content, setContent] = useState("");
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    api.brandFiles().then((res) => setFiles(res.files));
  }, []);

  useEffect(() => {
    if (activeKey === "__tools__") return;
    api.brandFile(activeKey).then((res) => {
      setContent(res.content);
      setDirty(false);
    });
  }, [activeKey]);

  const save = async () => {
    await api.saveBrandFile(activeKey, content);
    setDirty(false);
    onNotify(`Guardado ${activeKey} (con respaldo .bak)`);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
      <div className="glass-card rounded-2xl p-3 space-y-1.5 h-fit">
        <div className="px-2 py-1 text-xs font-mono uppercase text-zinc-400">Reglas y Marca</div>
        {files.map((f) => (
          <button
            key={f.key}
            onClick={() => setActiveKey(f.key)}
            className={`w-full text-left px-3 py-2.5 rounded-xl text-xs transition ${
              activeKey === f.key ? "bg-violet-500/20 border border-violet-400/40 text-white" : "hover:bg-white/5 text-zinc-300"
            }`}
          >
            <div className="font-semibold flex items-center gap-1.5">
              <FileText className="w-3.5 h-3.5 text-violet-300" /> {f.label}
            </div>
            <div className="text-[11px] text-zinc-400 mt-0.5">{f.desc}</div>
          </button>
        ))}
        <button
          onClick={() => setActiveKey("__tools__")}
          className={`w-full text-left px-3 py-2.5 rounded-xl text-xs transition ${
            activeKey === "__tools__"
              ? "bg-emerald-500/20 border border-emerald-400/40 text-white"
              : "hover:bg-white/5 text-zinc-300"
          }`}
        >
          <div className="font-semibold flex items-center gap-1.5">
            <Wrench className="w-3.5 h-3.5 text-emerald-300" /> Herramientas & MCP
          </div>
          <div className="text-[11px] text-zinc-400 mt-0.5">Estado de binarios, claves y Antigravity</div>
        </button>
      </div>

      <div className="lg:col-span-3 glass-card rounded-2xl p-5">
        {activeKey === "__tools__" ? (
          <div className="space-y-5">
            <h3 className="text-lg font-bold">Diagnóstico del sistema & MCP</h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3 text-xs">
              {Object.entries(health?.tools || {}).map(([k, ok]) => (
                <div key={k} className="bg-black/40 border border-white/10 rounded-xl p-3 flex items-center justify-between">
                  <span className="font-mono">{k}</span>
                  {ok ? <CheckCircle2 className="w-4 h-4 text-emerald-400" /> : <XCircle className="w-4 h-4 text-rose-400" />}
                </div>
              ))}
              {Object.entries(health?.keys || {}).map(([k, ok]) => (
                <div key={k} className="bg-black/40 border border-white/10 rounded-xl p-3 flex items-center justify-between">
                  <span className="font-mono">key:{k}</span>
                  {ok ? (
                    <span className="text-emerald-300 font-mono">configurada</span>
                  ) : (
                    <span className="text-zinc-500 font-mono">vacía</span>
                  )}
                </div>
              ))}
            </div>

            <div className="bg-black/50 border border-white/10 rounded-2xl p-4 space-y-2 text-xs">
              <div className="font-semibold flex items-center gap-2">
                <Terminal className="w-4 h-4 text-emerald-300" /> Servidor MCP de Trendverso Studio
              </div>
              <p className="text-zinc-400">
                Configurado en <code>.agents/mcp_config.json</code>. Permite controlar la cola, pausar, consultar estado y cambiar
                el proveedor de cada agente conversando desde Antigravity o Claude Code.
              </p>
              <pre className="bg-black/70 p-3 rounded-xl font-mono text-[11px] text-emerald-200 overflow-x-auto">
{`{
  "mcpServers": {
    "trendverso-studio": {
      "command": "${health?.workspace || "/Users/freddy/Documents/trendverso"}/.venv/bin/python",
      "args": ["${health?.workspace || "/Users/freddy/Documents/trendverso"}/studio/mcp_server.py"]
    }
  }
}`}
              </pre>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div className="text-sm font-bold">Editando: {files.find((x) => x.key === activeKey)?.label || activeKey}</div>
              <button
                onClick={save}
                disabled={!dirty}
                className={`px-4 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 ${
                  dirty ? "bg-violet-600 text-white" : "bg-white/5 text-zinc-500 cursor-not-allowed"
                }`}
              >
                <Save className="w-3.5 h-3.5" /> Guardar
              </button>
            </div>
            <textarea
              value={content}
              onChange={(e) => {
                setContent(e.target.value);
                setDirty(true);
              }}
              className="w-full h-[65vh] bg-black/50 border border-white/10 rounded-xl p-4 font-mono text-xs leading-relaxed text-zinc-200 focus:outline-none focus:border-violet-400/50"
            />
          </div>
        )}
      </div>
    </div>
  );
};
