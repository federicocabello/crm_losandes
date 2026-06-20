import { useEffect, useMemo, useState } from "react";

type Filters = {
  empresa: string;
  agente: string;
  nombre: string;
  desde: string;
  hasta: string;
  tarea: string;
  tareaDesde: string;
  tareaHasta: string;
};

type FilterBarProps = {
  originalRows: any[];
  empresas: string[];
  agentes: string[];
  tareas: any[];
  onFilteredRows?: (rows: any[]) => void;
};

export default function FilterBar({
  originalRows,
  empresas,
  agentes,
  tareas,
  onFilteredRows,
}: FilterBarProps) {
  const [filters, setFilters] = useState<Filters>({
    empresa: "",
    agente: "",
    nombre: "",
    desde: "",
    hasta: "",
    tarea: "",
    tareaDesde: "",
    tareaHasta: "",
  });

  const norm = (s: unknown) =>
    String(s ?? "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/\p{Diacritic}/gu, "");

  const includesI = (haystack: unknown, needle: string) =>
    norm(haystack).includes(norm(needle));

  const parseHumanDateToDate = (human?: string): Date | null => {
    if (!human) return null;
    const d = new Date(human);
    if (!isNaN(d.getTime())) return d;

    const meses: Record<string, number> = {
      january: 0,
      february: 1,
      march: 2,
      april: 3,
      may: 4,
      june: 5,
      july: 6,
      august: 7,
      september: 8,
      october: 9,
      november: 10,
      december: 11,
      enero: 0,
      febrero: 1,
      marzo: 2,
      abril: 3,
      mayo: 4,
      junio: 5,
      julio: 6,
      agosto: 7,
      septiembre: 8,
      setiembre: 8,
      octubre: 9,
      noviembre: 10,
      diciembre: 11,
    };

    const m = human.trim().split(/\s+/);
    if (m.length >= 3) {
      const day = parseInt(m[0], 10);
      const month = meses[m[1].toLowerCase()];
      const year = parseInt(m[2], 10);
      if (!isNaN(day) && month >= 0 && !isNaN(year)) {
        const dd = new Date(year, month, day);
        return isNaN(dd.getTime()) ? null : dd;
      }
    }
    return null;
  };

  const matchEmpresa = (row: any[]) =>
    !filters.empresa || String(row?.[0] ?? "") === filters.empresa;

  const matchAgente = (row: any[]) =>
    !filters.agente || String(row?.[1] ?? "") === filters.agente;

  const matchNombreTelDir = (row: any[]) => {
    if (!filters.nombre) return true;
    const nombre = row?.[2] ?? "";
    const telefono = row?.[3] ?? "";
    const direccion = row?.[13] ?? "";
    return (
      includesI(nombre, filters.nombre) ||
      includesI(telefono, filters.nombre) ||
      includesI(direccion, filters.nombre)
    );
  };

  const matchFechaRegistro = (row: any[]) => {
    if (!filters.desde && !filters.hasta) return true;
    const raw = String(row?.[8] ?? "");
    if (!raw) return false;

    const iso = raw.slice(0, 10);
    if (filters.desde && iso < filters.desde) return false;
    if (filters.hasta && iso > filters.hasta) return false;
    return true;
  };

  const matchTarea = (row: any[]) => {
    if (!filters.tarea) return true;
    const nombreTarea = String(row?.[9] ?? "");
    return includesI(nombreTarea, filters.tarea);
  };

  const matchFechaTarea = (row: any[]) => {
    if (!filters.tareaDesde && !filters.tareaHasta) return true;
    const human = row?.[16];
    const d = parseHumanDateToDate(human);
    if (!d) return false;

    if (filters.tareaDesde) {
      const from = new Date(filters.tareaDesde + "T00:00:00");
      if (d < from) return false;
    }
    if (filters.tareaHasta) {
      const to = new Date(filters.tareaHasta + "T23:59:59");
      if (d > to) return false;
    }
    return true;
  };

  const filteredRows = useMemo(() => {
    const base: any[] = Array.isArray(originalRows) ? originalRows : [];

    return base
      .filter(matchEmpresa)
      .filter(matchAgente)
      .filter(matchNombreTelDir)
      .filter(matchFechaRegistro)
      .filter(matchTarea)
      .filter(matchFechaTarea);
  }, [
    originalRows,
    filters.empresa,
    filters.agente,
    filters.nombre,
    filters.desde,
    filters.hasta,
    filters.tarea,
    filters.tareaDesde,
    filters.tareaHasta,
  ]);

  useEffect(() => {
    onFilteredRows?.(filteredRows);
  }, [filteredRows, onFilteredRows]);

  const handle = (
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>,
  ) => {
    const { name, value } = e.target;
    setFilters((f) => ({ ...f, [name]: value }));
  };

  const handleReset = () => {
    setFilters({
      empresa: "",
      agente: "",
      nombre: "",
      desde: "",
      hasta: "",
      tarea: "",
      tareaDesde: "",
      tareaHasta: "",
    });
  };

  const fieldClass =
    "h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm font-semibold text-slate-800 outline-none transition focus:border-teal-500 focus:ring-4 focus:ring-teal-100";
  const labelClass =
    "mb-1 block text-[11px] font-black uppercase tracking-wide text-slate-500";

  return (
    <section className="rounded-xl border border-slate-200 bg-white/95 p-3 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-black uppercase tracking-wide text-slate-800">
            Filtros
          </h3>
          <p className="text-xs font-semibold text-slate-500">
            Buscar por cliente, empresa, agente, fecha o tarea.
          </p>
        </div>
        <button
          type="button"
          onClick={handleReset}
          className="h-9 rounded-lg border border-slate-300 bg-slate-50 px-3 text-xs font-black text-slate-700 transition hover:bg-slate-100">
          Limpiar filtros
        </button>
      </div>

      <div className="grid gap-2 xl:grid-cols-[minmax(420px,1.15fr)_minmax(300px,0.8fr)_minmax(420px,1.1fr)]">
        <div className="grid gap-2 rounded-lg border border-slate-100 bg-slate-50/70 p-2 sm:grid-cols-[1fr_1fr_1.35fr]">
          <label>
            <span className={labelClass}>Empresa</span>
            <select
              name="empresa"
              value={filters.empresa}
              onChange={handle}
              className={fieldClass}>
              <option value="">Todas</option>
              {empresas.map((e) => (
                <option key={e} value={e}>
                  {e}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span className={labelClass}>Agente</span>
            <select
              name="agente"
              value={filters.agente}
              onChange={handle}
              className={fieldClass}>
              <option value="">Todos</option>
              {agentes.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span className={labelClass}>Cliente</span>
            <input
              type="text"
              name="nombre"
              placeholder="Cliente, teléfono o dirección"
              className={fieldClass}
              value={filters.nombre}
              onChange={handle}
            />
          </label>
        </div>

        <div className="grid gap-2 rounded-lg border border-slate-100 bg-slate-50/70 p-2 sm:grid-cols-2">
          <label>
            <span className={labelClass}>Registro desde</span>
            <input
              type="date"
              name="desde"
              value={filters.desde}
              onChange={handle}
              className={fieldClass}
            />
          </label>

          <label>
            <span className={labelClass}>Registro hasta</span>
            <input
              type="date"
              name="hasta"
              value={filters.hasta}
              onChange={handle}
              className={fieldClass}
            />
          </label>
        </div>

        <div className="grid gap-2 rounded-lg border border-slate-100 bg-slate-50/70 p-2 sm:grid-cols-[1.25fr_1fr_1fr]">
          <label>
            <span className={labelClass}>Tarea</span>
            <select
              name="tarea"
              value={filters.tarea}
              onChange={handle}
              className={fieldClass}>
              <option value="">Todas</option>
              {tareas.map(
                (nombre) =>
                  nombre[1] != "" && (
                    <option key={nombre[1]} value={nombre[1]}>
                      {nombre[1]}
                    </option>
                  ),
              )}
            </select>
          </label>

          <label>
            <span className={labelClass}>Tarea desde</span>
            <input
              type="date"
              name="tareaDesde"
              value={filters.tareaDesde}
              onChange={handle}
              className={fieldClass}
            />
          </label>

          <label>
            <span className={labelClass}>Tarea hasta</span>
            <input
              type="date"
              name="tareaHasta"
              value={filters.tareaHasta}
              onChange={handle}
              className={fieldClass}
            />
          </label>
        </div>
      </div>
    </section>
  );
}

