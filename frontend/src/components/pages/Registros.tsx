import { useCallback, useEffect, useMemo, useState } from "react";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import {
  faFilePdf,
  faAddressCard,
  faBriefcase,
  faCircleUser,
  faHeadphones,
  faIndustry,
  faLocationDot,
  faNoteSticky,
  faPhone,
  faPhoneVolume,
  faThumbsDown,
  faXmark,
  faPlus,
  faTrash,
  faFileSignature,
  faImage,
  faArrowUpRightFromSquare,
} from "@fortawesome/free-solid-svg-icons";
import ReactPaginate from "react-paginate";
import { faCalendar } from "@fortawesome/free-solid-svg-icons/faCalendar";
import DatePicker, { registerLocale } from "react-datepicker";
import { es } from "date-fns/locale";
import "react-datepicker/dist/react-datepicker.css";
import FilterBar from "../organism/Filter";
import { useNavigate } from "react-router-dom";

registerLocale("es", es);

const PAGE_SIZE = 15;

function LosAndesLoader() {
  return (
    <div className="grid min-h-[360px] place-items-center rounded-2xl border border-slate-200 bg-white/95 shadow-sm">
      <div className="w-full max-w-md px-8 text-center">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-slate-950 text-xl font-black text-white shadow-lg shadow-slate-950/20">
          LA
        </div>
        <p className="text-sm font-black uppercase tracking-[0.24em] text-teal-700">
          Los Andes
        </p>
        <h2 className="mt-2 text-xl font-black text-slate-950">
          Cargando registros
        </h2>
        <div className="mt-5 h-2 overflow-hidden rounded-full bg-slate-200">
          <div className="h-full w-1/3 animate-[losAndesLoad_1.15s_ease-in-out_infinite] rounded-full bg-gradient-to-r from-teal-600 via-blue-600 to-slate-900" />
        </div>
        <p className="mt-3 text-xs font-semibold text-slate-500">
          Preparando datos, filtros y tareas.
        </p>
      </div>
    </div>
  );
}

function formatLocalDateTime(date?: Date | null) {
  if (!date) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  const yyyy = date.getFullYear();
  const mm = pad(date.getMonth() + 1);
  const dd = pad(date.getDate());
  const hh = pad(date.getHours());
  const min = pad(date.getMinutes());
  return `${yyyy}-${mm}-${dd} ${hh}:${min}`;
}

function formatTo12h(dateString: string | undefined | null): string {
  if (!dateString) return "";
  // Match time pattern HH:MM:SS or HH:MM in the string
  return dateString.replace(/(\d{1,2}):(\d{2})(?::(\d{2}))?/, (_, h, m) => {
    let hour = parseInt(h, 10);
    const ampm = hour >= 12 ? "PM" : "AM";
    hour = hour % 12 || 12;
    return `${hour}:${m} ${ampm}`;
  });
}

const COLS = {
  empresa: 0,
  agente: 1,
  cliente: 2,
  tarea: 12,
  fechaISO: 8,
  colorHex: 14,
};

export default function Registros() {
  type Motivo = { razon: string };
  const [tablas, setTablas] = useState<any[]>([]);
  const [allRows, setAllRows] = useState<any>({});
  const [page, setPage] = useState(0);
  const [changeClient, setChangeClient] = useState(false);
  const [loading, setLoading] = useState(false);
  // const [cliente, setCliente] = useState("");
  const [modCliente, setModCliente] = useState("");
  const [accion, setAccion] = useState("");
  const [idfecha, setIdFecha] = useState("");
  const [redireccion, setRedireccion] = useState("");
  const [telefono, setTelefono] = useState("");
  const [nombre, setNombre] = useState("");
  const [motivo, setMotivo] = useState<Motivo[]>([]);
  const [motivSelect, setMotivoSelect] = useState<string>("");
  const [motivoOpen, setMotivoOpen] = useState(false);
  const [nota, setNota] = useState<string | null>("");
  const [changeTarea, setChangeTarea] = useState(false);
  const [selectedDate, setSelectedDate] = useState<Date | null>(null);

  const [selectTarea, setSelectTarea] = useState(0);
  const [selectTareaId, setSelectTareaId] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [pdfSeleccionado, setPdfSeleccionado] = useState<{
    fechaISO: string;
    url: string;
  } | null>(null);

  const navigate = useNavigate();

  const norm = (v: unknown) => String(v ?? "").trim();

  const abrirModalPDF = (fechaISO: string, url: string) => {
    setPdfSeleccionado({ fechaISO, url });
    setModalOpen(true);
  };

  const confirmarCambioPDF = () => {
    if (pdfSeleccionado) {
      nuevoPDFexistente(pdfSeleccionado.fechaISO, "si", pdfSeleccionado.url);
    }
    setModalOpen(false);
    setPdfSeleccionado(null);
  };

  const cancelarCambioPDF = () => {
    setModalOpen(false);
    setPdfSeleccionado(null);
  };

  const getMotivos = async () => {
    try {
      const resp = await fetch("/get_motivos", {
        credentials: "include",
      });
      const e = await resp.json();
      setMotivo(e);
    } catch (err) {
      alert(`Ocurrió un error ${err}`);
    }
  };

  const deleteMotivo = async () => {
    const confirm2 = confirm("Desea eliminar el motivo");
    const formData = new FormData();
    formData.append("eliminarm", motivSelect);

    if (confirm2) {
      try {
        const res = await fetch("/motivos/eliminar", {
          credentials: "include",
          method: "POST",
          body: formData,
        });

        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        setMotivoSelect("");
        getMotivos();
      } catch (err) {
        alert(`Selecciona un motivo para eliminar ${err}`);
      }
    }
  };

  const addMotivo = async () => {
    const motivo = prompt("Nuevo Motivo:");
    const confirm2 = confirm("Desea agregar un motivo?");
    if (!motivo) return;

    const formData = new FormData();
    formData.append("nuevom", motivo);
    if (confirm2) {
      try {
        const res = await fetch("/motivos/nuevo", {
          credentials: "include",
          method: "POST",
          body: formData,
        });

        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        getMotivos();
      } catch (err) {
        alert(`Ese motivo ya existe ${err}`);
      }
    }
  };

  const cambiarCliente = (dato: string) => {
    setModCliente(dato);
    setChangeClient(true);
  };
  const cambiarClienteQuit = () => {
    setChangeClient(false);
  };

  function abrirPantallaFirma(pdfName: string, fecha: string) {
    const url = `/hoja_de_inspeccion/firmar?file=${encodeURIComponent(
      pdfName,
    )}&idfecha=${fecha}`;
    window.open(url, "_blank", "noopener,noreferrer");
  }

  function nuevoPDFexistente(idfecha: string, existe: string, url: string) {
    const formData = new FormData();
    formData.append("existe", existe);
    formData.append("idfecha", idfecha);
    fetch("/hoja_de_inspeccion/generarpdf", {
      credentials: "include",
      method: "POST",
      body: formData,
    })
      .then((res) => res.json())
      .then(() =>
        setTimeout(
          () => (window.open(url, "_blank", "noopener,noreferrer"), loadData()),
          700,
        ),
      )
      .catch((err) => alert(`Ocurrió un error ${err}`));
  }

  function nuevoPDF(
    idfecha: string,
    existe: string,
    nombre: string,
    direccion: string,
    telefono: string,
    empresa: string,
  ) {
    const inputFile = document.getElementById(
      idfecha + "inputfile",
    ) as HTMLInputElement | null;
    const file = inputFile?.files?.[0];
    const formData = new FormData();
    formData.append("existe", existe);
    formData.append("idfecha", idfecha);
    formData.append(
      "datos",
      JSON.stringify([nombre, direccion, telefono, empresa]),
    );
    if (file) formData.append("mapa", file);

    fetch("/hoja_de_inspeccion/generarpdf", {
      credentials: "include",
      method: "POST",
      body: formData,
    })
      .then((res) => res.json())
      .then((e) => {
        const ancor = document.createElement("a");
        ancor.setAttribute("href", e.pdfName);
        const div = document.getElementById("newPdf");
        div?.appendChild(ancor);
        ancor?.click();
        loadData();
      })
      .catch((err) => alert(`Ocurrió un error ${err}`));
  }

  function triggerFileInput(
    itemId: string,
    nombre: string,
    direccion: string,
    telefono: string,
    empresa: string,
  ) {
    const input = document.getElementById(
      itemId + "inputfile",
    ) as HTMLInputElement | null;
    if (!input) return;
    input.click();
    input.onchange = function () {
      nuevoPDF(itemId, "no", nombre, direccion, telefono, empresa);
    };
  }
  const handleFilteredRows = useCallback((rows: any[]) => {
    setTablas(rows ?? []);
    setPage(0);
  }, []);

  async function loadData() {
    setLoading(true);
    try {
      const res = await fetch(`/registros`, {
        credentials: "include",
        method: "POST",
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();

      const tablas = json.tablas ?? json ?? [];

      const empresas =
        json.empresas ??
        Array.from(new Set(tablas.map((r: any) => r[COLS.empresa]))).sort();

      const agentes =
        json.agentes_purgados ??
        json.agentes ??
        Array.from(new Set(tablas.map((r: any) => r[COLS.agente]))).sort();

      const tareasNombres: string[] =
        json.tareas_empresa ??
        Array.from(
          new Set(
            tablas
              .map((r: any) => r[9])
              .filter((x: any) => x != null && x !== ""),
          ),
        ).sort();

      const normalized = {
        ...json,
        tablas,
        empresas,
        agentes_purgados: agentes,
        agentes,
        tareas_empresa: tareasNombres,
      };
      setAllRows(normalized);
      setTablas(tablas);
      setPage(0);
    } catch (err) {
      console.error("el error es", err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
    getMotivos();
  }, []);

  const monthMap: Record<string, number> = {
    // English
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
    jan: 0,
    feb: 1,
    mar: 2,
    apr: 3,
    jun: 5,
    jul: 6,
    aug: 7,
    sep: 8,
    oct: 9,
    nov: 10,
    dec: 11,

    // Spanish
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

  function parseLongDate(dateStr?: string, timeStr?: string): Date | null {
    if (!dateStr) return null;

    // Limpia comas y espacios dobles, y normaliza minúsculas
    const clean = dateStr.replace(/,/g, "").trim();
    const parts = clean.split(/\s+/); // ej: ["11","febrero","2026"]

    if (parts.length < 3) return null;

    const day = Number(parts[0]);
    const monthName = (parts[1] || "").toLowerCase();
    const year = Number(parts[2]);

    const month = monthMap[monthName];
    if (!Number.isFinite(day) || !Number.isFinite(year) || month === undefined)
      return null;

    const d = new Date(year, month, day);

    const [h, m] = (timeStr || "00:00").split(":");
    d.setHours(Number(h) || 0, Number(m) || 0, 0, 0);

    return isNaN(d.getTime()) ? null : d;
  }

  const total = tablas.length;
  const totalRegistros = Array.isArray(allRows.tablas) ? allRows.tablas.length : total;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const rows = useMemo(() => {
    const start = page * PAGE_SIZE;
    return tablas.slice(start, start + PAGE_SIZE);
  }, [tablas, page]);

  useEffect(() => {
    if (page > totalPages - 1) {
      setPage(0);
    }
  }, [totalPages, page]);

  const colCount = rows[0]?.length ?? 0;

  const handlePageChange = (e: { selected: number }) => {
    setPage(e.selected);
  };

  type PropsRegistro = {
    datonuevo: string;
    idfecha: string;
    accion: string | null | undefined;
    nombre: string;
    nota: string | null;
    telefono: string | null;
    redireccion: string | null;
  };

  function cambiarRegistro({
    datonuevo,
    nota,
    idfecha,
    accion,
    nombre,
    telefono,
    redireccion,
  }: PropsRegistro) {
    const formData = {
      datonuevo,
      nota,
      idfecha,
      accion,
      nombre,
      telefono,
      redireccion,
    };

    fetch(`/registros/editarregistro/actualizar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(formData),
    })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then(() => {
        loadData();
        cambiarClienteQuit();
        setChangeTarea(false);
      })
      .catch((err) => {
        console.error("Error al actualizar:", err);
        alert(
          "Ocurrió un error en el sistema, contactate con el administrador",
        );
        cambiarClienteQuit();
        setChangeTarea(false);
      });
  }

  function BotonSeguimiento({
    telefono,
    nombre,
  }: {
    telefono: string;
    nombre: string;
  }) {
    const url = `/seguimiento/${encodeURIComponent(
      telefono,
    )}/${encodeURIComponent(nombre)}`;
    window.location.assign(url);
  }

  function irAHojaInspeccion({
    fecha,
    empresa,
  }: {
    fecha: string;
    empresa: string;
  }) {
    sessionStorage.setItem("fecha", fecha);
    sessionStorage.setItem("empresa", empresa);
    navigate("/inspeccion");
  }

  const rowKey = (row: any, i: number) =>
    row?.[COLS.fechaISO] ??
    `${row?.[COLS.empresa]}-${row?.[COLS.cliente]}-${row?.[3]}-${i}`;

  return (
    <div className="min-h-screen bg-slate-50 p-3 text-slate-900 sm:p-4">
      <style>{`
        @keyframes losAndesLoad {
          0% { transform: translateX(-120%); }
          50% { transform: translateX(110%); }
          100% { transform: translateX(320%); }
        }
      `}</style>

      <section className="mb-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <p className="text-[11px] font-black uppercase tracking-[0.22em] text-teal-700">
              Los Andes
            </p>
            <h1 className="text-2xl font-black leading-tight text-slate-950 sm:text-3xl">
              Panel de registros
            </h1>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:flex sm:items-center">
            <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2">
              <span className="block text-[11px] font-black uppercase tracking-wide text-slate-500">
                Mostrando
              </span>
              <strong className="text-2xl font-black text-slate-950">{total}</strong>
            </div>
            <div className="rounded-xl border border-teal-200 bg-teal-50 px-4 py-2">
              <span className="block text-[11px] font-black uppercase tracking-wide text-teal-700">
                Total
              </span>
              <strong className="text-2xl font-black text-teal-900">{totalRegistros}</strong>
            </div>
          </div>
        </div>
      </section>

      {loading ? (
        <LosAndesLoader />
      ) : (
        <div className="space-y-3">
          <FilterBar
            originalRows={allRows.tablas ?? []}
            empresas={allRows.empresas ?? []}
            agentes={allRows.agentes_purgados ?? allRows.agentes ?? []}
            tareas={allRows.tareas ?? []}
            onFilteredRows={handleFilteredRows}
          />

          <div className="overflow-x-auto">
          <table
            className="m-auto min-w-[1180px] table-fixed leading-5"
            style={{ borderCollapse: "separate", borderSpacing: "0 5px", width: "100%" }}>
            <colgroup>
              <col style={{ width: "12%" }} />
              <col style={{ width: "11%" }} />
              <col style={{ width: "16%" }} />
              <col style={{ width: "43%" }} />
              <col style={{ width: "18%" }} />
            </colgroup>
            <tbody>
              {rows.map((row, i) => (
                <tr
                  key={rowKey(row, i)}
                  style={{ backgroundColor: `#${row[COLS.colorHex]}` }}
                  className="align-top transition hover:brightness-[0.98]">
                  <td className="rounded-l-xl border-y border-l border-slate-200 p-2 align-top">
                    <div className="flex items-center gap-2">
                      <span className="inline-flex h-9 w-9 flex-none items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                        <FontAwesomeIcon icon={faIndustry} />
                      </span>
                      <select
                        className="h-9 min-w-0 flex-1 cursor-pointer rounded-lg border border-slate-300 bg-white/90 px-2 text-sm font-bold text-slate-800 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-100"
                        name="empresa"
                        value={norm(row[COLS.empresa])}
                        onChange={(e) => {
                          const nuevaEmpresa = e.target.value;
                          cambiarRegistro({
                            datonuevo: nuevaEmpresa,
                            nota: row[5],
                            idfecha: row[COLS.fechaISO],
                            accion: "empresa",
                            nombre: row[COLS.cliente],
                            telefono: row[3],
                            redireccion: row[13],
                          });
                        }}>
                        {allRows.empresas?.map((e: string, j: number) => (
                          <option key={j} value={norm(e)}>
                            {e}
                          </option>
                        ))}
                      </select>
                    </div>
                  </td>

                  <td className="border-y border-slate-200 p-2 align-top">
                    <div className="flex items-center gap-2">
                      <span className="inline-flex h-9 w-9 flex-none items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                        <FontAwesomeIcon icon={faHeadphones} />
                      </span>
                      <select
                        className="h-9 min-w-0 flex-1 cursor-pointer rounded-lg border border-slate-300 bg-white/90 px-2 text-sm font-bold text-slate-800 outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-100"
                        name="agente"
                        value={norm(row[COLS.agente])}
                        onChange={(e) => {
                          const nuevoAgente = e.target.value;
                          cambiarRegistro({
                            datonuevo: nuevoAgente,
                            nota: row[5],
                            idfecha: row[COLS.fechaISO],
                            accion: "agente",
                            nombre: row[COLS.cliente],
                            telefono: row[3],
                            redireccion: row[13],
                          });
                        }}>
                        {(allRows.agentes ?? allRows.agentes_purgados ?? []).map(
                          (a: string, j: number) => (
                            <option key={j} value={norm(a)}>
                              {a}
                            </option>
                          ),
                        )}
                      </select>
                    </div>
                  </td>
                  <td className="border-y border-slate-200 p-2 align-top">
                    <div className="flex justify-between gap-2">
                      <div className="min-w-0 space-y-1 text-sm font-bold text-slate-900">
                        <p className="flex items-start gap-2 break-words">
                          <button
                            type="button"
                            className="mt-0.5 inline-flex h-7 w-7 flex-none cursor-pointer items-center justify-center rounded-lg bg-slate-100 text-slate-700 transition hover:bg-slate-200"
                            onClick={() => {
                              setAccion("nombre");
                              setNombre(row[COLS.cliente]);
                              setNota(row[5]);
                              setRedireccion(row[13]);
                              setIdFecha(row[COLS.fechaISO]);
                              setTelefono(row[3]);
                              cambiarCliente(row[COLS.cliente]);
                            }}>
                            <FontAwesomeIcon icon={faCircleUser} />
                          </button>
                          <span className="min-w-0 rounded-lg bg-white/85 px-2 py-1 shadow-sm">{row?.[COLS.cliente]}</span>
                        </p>

                        <p className="flex items-start gap-2 break-words">
                          <button
                            type="button"
                            className="mt-0.5 inline-flex h-7 w-7 flex-none cursor-pointer items-center justify-center rounded-lg bg-slate-100 text-slate-700 transition hover:bg-slate-200"
                            onClick={() => {
                              setAccion("telefono");
                              setNombre(row[COLS.cliente]);
                              setNota(row[5]);
                              setRedireccion(row[13]);
                              setIdFecha(row[COLS.fechaISO]);
                              setTelefono(row[3]);
                              cambiarCliente(row[3]);
                            }}>
                            <FontAwesomeIcon icon={faPhone} />
                          </button>
                          <span className="min-w-0 rounded-lg bg-white/85 px-2 py-1 shadow-sm">{row?.[3]}</span>
                        </p>

                        {row[13] !== "" && (
                          <p className="flex items-start gap-2 break-words text-xs text-slate-600">
                            <button
                              type="button"
                              className="mt-0.5 inline-flex h-7 w-7 flex-none cursor-pointer items-center justify-center rounded-lg bg-slate-100 text-slate-700 transition hover:bg-slate-200"
                              onClick={() => {
                                setAccion("direccion");
                                setNota(row[5]);
                                setNombre(row[COLS.cliente]);
                                setRedireccion(row[13]);
                                setIdFecha(row[COLS.fechaISO]);
                                setTelefono(row[3]);
                                cambiarCliente(row[13]);
                              }}>
                              <FontAwesomeIcon icon={faLocationDot} />
                            </button>
                            <span className="min-w-0 rounded-lg bg-white/85 px-2 py-1 shadow-sm">{row?.[13]}</span>
                          </p>
                        )}
                      </div>

                      <div className="flex flex-none flex-col gap-1.5">
                        {row[3] !== "" ? (
                          <button
                            type="button"
                            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-teal-50 text-teal-700 transition hover:bg-teal-100"
                            onClick={() =>
                              BotonSeguimiento({
                                nombre: row[COLS.cliente],
                                telefono: row[3],
                              })
                            }>
                            <FontAwesomeIcon icon={faAddressCard} />
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-amber-50 text-amber-700 transition hover:bg-amber-100"
                            onClick={() => {
                              setAccion("telefono sin registrar");
                              setNombre(row[COLS.cliente]);
                              setRedireccion("");
                              setIdFecha(row[COLS.fechaISO]);
                              setTelefono("");
                              cambiarCliente("");
                            }}>
                            <FontAwesomeIcon icon={faPhoneVolume} />
                          </button>
                        )}

                        {(row[9] === "YA INSTALÓ" ||
                          row[9] === "INSPECCIÓN PROGRAMADA" ||
                          row[9] === "INSPECCIÓN REALIZADA" ||
                          row[9] === "INSTALACIÓN PROGRAMADA" ||
                          row[9] === "SERVICIO FINALIZADO") && (
                          <>
                            <button
                              type="button"
                              className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-blue-50 text-blue-700 transition hover:bg-blue-100"
                              onClick={() =>
                                irAHojaInspeccion({
                                  fecha: row[COLS.fechaISO],
                                  empresa: row[COLS.empresa],
                                })
                              }>
                              <FontAwesomeIcon icon={faCalendar} />
                            </button>

                            {row[15] == "1" &&
                              allRows.pdfs?.map((hoja: any) =>
                                row[COLS.fechaISO] === hoja[1] && (
                                  <button
                                    type="button"
                                    className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-red-50 text-red-700 transition hover:bg-red-100"
                                    key={`pdf-${hoja[0]}`}
                                    onClick={() => {
                                      const url = `/static/hojas/HOJA_${hoja[0]}_${hoja[2]}_${hoja[3]}.pdf`;
                                      abrirModalPDF(row[COLS.fechaISO], url);
                                    }}>
                                    <FontAwesomeIcon icon={faFilePdf} />
                                  </button>
                                ),
                              )}

                            {row[15] == "1" &&
                              allRows.pdfs?.map(
                                (hoja: any) =>
                                  row[COLS.fechaISO] === hoja[1] &&
                                  hoja[4] == "0" && (
                                    <button
                                      type="button"
                                      className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-indigo-50 text-indigo-700 transition hover:bg-indigo-100"
                                      key={`firma-${hoja[0]}`}
                                      onClick={() => {
                                        abrirPantallaFirma(
                                          `static/hojas/HOJA_${hoja[0]}_${hoja[2]}_${hoja[3]}.pdf`,
                                          row[COLS.fechaISO],
                                        );
                                      }}>
                                      <FontAwesomeIcon icon={faFileSignature} />
                                    </button>
                                  ),
                              )}

                            {row[15] == "1" &&
                              allRows.pdfs?.map(
                                (hoja: any) =>
                                  row[COLS.fechaISO] === hoja[1] &&
                                  hoja[4] == "1" && (
                                    <button
                                      type="button"
                                      className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-indigo-50 text-indigo-700 transition hover:bg-indigo-100"
                                      key={`abrir-${hoja[0]}`}
                                      onClick={() => {
                                        const baseUrl = `/static/hojas/HOJA_${hoja[0]}_${hoja[2]}_${hoja[3]}.pdf`;
                                        window.open(
                                          baseUrl,
                                          "_blank",
                                          "noopener,noreferrer",
                                        );
                                      }}>
                                      <FontAwesomeIcon icon={faArrowUpRightFromSquare} />
                                    </button>
                                  ),
                              )}

                            {row[15] == "0" && (
                              <button
                                type="button"
                                className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-slate-800 text-white transition hover:bg-slate-900"
                                onClick={() =>
                                  triggerFileInput(
                                    row[COLS.fechaISO],
                                    row[COLS.cliente],
                                    row[13],
                                    row[3],
                                    row[COLS.empresa],
                                  )
                                }>
                                <FontAwesomeIcon icon={faImage} />
                              </button>
                            )}
                            <input
                              type="file"
                              style={{ display: "none" }}
                              id={`${row[COLS.fechaISO]}inputfile`}
                            />
                          </>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="border-y border-slate-200 p-2 align-top">
                    <div className="mb-2 flex items-center justify-between gap-2 text-xs font-black text-slate-950">
                      <span>
                        <FontAwesomeIcon icon={faCalendar} /> Registro del {formatTo12h(row?.[7])}
                      </span>
                      <button
                        type="button"
                        className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-blue-50 text-blue-700 transition hover:bg-blue-100"
                        onClick={() => {
                          setAccion("nota");
                          setNombre(row[COLS.cliente]);
                          setRedireccion(row[13]);
                          setIdFecha(row[COLS.fechaISO]);
                          setTelefono(row[3]);
                          cambiarCliente(row[5]);
                        }}>
                        <FontAwesomeIcon icon={faNoteSticky} />
                      </button>
                    </div>
                    <div className="min-h-24 whitespace-pre-wrap break-words rounded-xl border border-slate-200 bg-white/75 p-3 text-sm font-semibold leading-6 text-slate-900">
                      {row?.[5] || "Sin nota cargada"}
                    </div>
                    {row[9] == "NO LE INTERESA" && String(row[12] ?? "").trim() !== "" && (
                      <div className="mt-2 rounded-xl border border-red-200 bg-white/80 p-3 shadow-sm">
                        <div className="mb-1 flex items-center gap-2 text-[11px] font-black uppercase tracking-wide text-red-700">
                          <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-red-100 text-red-700">
                            <FontAwesomeIcon icon={faXmark} />
                          </span>
                          No le interesa
                        </div>
                        <p className="whitespace-pre-wrap break-words rounded-lg bg-red-50 px-3 py-2 text-sm font-bold leading-5 text-red-900">
                          {row[12]}
                        </p>
                      </div>
                    )}
                  </td>
                  <td className="rounded-r-xl border-y border-r border-slate-200 p-2 align-top">
                    <div className="flex items-start justify-between gap-3">
                      <button
                        type="button"
                        className="group flex min-w-0 flex-1 cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-white/85 px-3 py-2 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-teal-300 hover:bg-white hover:shadow-md"
                        onClick={() => {
                          setNota(row[5]);
                          setModCliente(row[5]);
                          const parsed = parseLongDate(row[16], row[11]);
                          setSelectedDate(parsed);
                          setAccion("nota");
                          setNombre(row[COLS.cliente]);
                          setRedireccion(row[6]);
                          setIdFecha(row[COLS.fechaISO]);
                          setTelefono(row[3]);
                          setSelectTarea(row[9]);
                          setSelectTareaId(row[6]);
                          setChangeTarea(true);
                        }}>
                        <span className="mt-0.5 inline-flex h-9 w-9 flex-none items-center justify-center rounded-lg bg-slate-900 text-white transition group-hover:bg-teal-700">
                          <FontAwesomeIcon icon={faBriefcase} />
                        </span>
                        <span className="min-w-0">
                          <span className="block text-[11px] font-black uppercase tracking-wide text-slate-500">
                            Tarea actual
                          </span>
                          <span className="block break-words text-sm font-black text-slate-900">
                            {row?.[9] || "Sin tarea"}
                          </span>
                          <span className="mt-1 flex flex-wrap items-center gap-1.5 text-xs font-bold text-slate-600">
                            <FontAwesomeIcon icon={faCalendar} />
                            {row?.[16] ? row[16] : "Sin fecha"}
                            {row?.[11] && <> a las {formatTo12h(row?.[11])}</>}
                          </span>
                        </span>
                      </button>

                      <button
                        type="button"
                        title="Marcar razon de desinteres"
                        className="inline-flex h-10 w-10 flex-none cursor-pointer items-center justify-center rounded-xl border border-red-200 bg-red-50 text-red-600 shadow-sm transition hover:-translate-y-0.5 hover:bg-red-100 hover:text-red-800"
                        onClick={() => {
                          setAccion("razon de desinteres");
                          setNombre(row[COLS.cliente]);
                          setRedireccion(row[13]);
                          setIdFecha(row[COLS.fechaISO]);
                          setTelefono(row[3]);
                          setNota(row[5]);
                          setMotivoOpen(true);
                        }}>
                        <FontAwesomeIcon icon={faThumbsDown} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}

              {rows.length === 0 && (
                <tr>
                  <td
                    colSpan={Math.max(1, colCount)}
                    style={{ padding: 12, textAlign: "center" }}>
                    Sin datos
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          </div>

          <div className="mt-6 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white px-3 py-3 shadow-sm sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm font-bold text-slate-600">
              Página <span className="text-slate-950">{page + 1}</span> de{" "}
              <span className="text-slate-950">{totalPages}</span>
            </p>
            <ReactPaginate
              breakLabel="…"
              nextLabel="Siguiente ›"
              previousLabel="‹ Anterior"
              onPageChange={handlePageChange}
              pageRangeDisplayed={3}
              marginPagesDisplayed={1}
              pageCount={totalPages}
              forcePage={page}
              containerClassName="flex flex-wrap items-center justify-center gap-1.5"
              pageClassName="rounded-lg"
              pageLinkClassName="flex h-9 min-w-9 cursor-pointer items-center justify-center rounded-lg border border-slate-200 bg-white px-3 text-sm font-black text-slate-700 transition hover:border-teal-300 hover:bg-teal-50 hover:text-teal-800"
              previousClassName="rounded-lg"
              previousLinkClassName="flex h-9 cursor-pointer items-center justify-center rounded-lg border border-slate-200 bg-white px-3 text-sm font-black text-slate-700 transition hover:border-teal-300 hover:bg-teal-50 hover:text-teal-800"
              nextClassName="rounded-lg"
              nextLinkClassName="flex h-9 cursor-pointer items-center justify-center rounded-lg border border-slate-200 bg-white px-3 text-sm font-black text-slate-700 transition hover:border-teal-300 hover:bg-teal-50 hover:text-teal-800"
              breakClassName="rounded-lg"
              breakLinkClassName="flex h-9 min-w-9 items-center justify-center rounded-lg px-3 text-sm font-black text-slate-400"
              activeClassName="[&>a]:border-teal-700 [&>a]:bg-teal-700 [&>a]:text-white"
              disabledClassName="opacity-40"
            />
          </div>
        </div>
      )}

      {changeClient && (
        <div className="fixed inset-0 bg-gray-500 bg-opacity-75 flex items-center justify-center p-4 ">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-7 space-y-4">
            <h2 className="text-2xl font-bold text-gray-900 mb-6">
              Modificar cliente
            </h2>
            <form className="space-y-4">
              <div>
                <label className="block text-lg font-bold text-gray-700 mb-2">
                  Dato del cliente {nombre}
                </label>
                <input
                  type="text"
                  name="cliente"
                  id="cliente"
                  onChange={(e) => setModCliente(e.target.value)}
                  defaultValue={modCliente}
                  className="border w-80 p-1 rounded-sm"
                />
              </div>
            </form>
            <div className="flex gap-2">
              <button
                className="px-5 py-3 bg-red-400 rounded-sm cursor-pointer"
                onClick={cambiarClienteQuit}>
                Cancelar
              </button>
              <button
                className="px-5 py-3 bg-green-400 rounded-sm cursor-pointer"
                onClick={() => {
                  console.log(modCliente);
                  cambiarRegistro({
                    datonuevo: modCliente,
                    nota: nota,
                    idfecha: idfecha,
                    accion: accion,
                    nombre: nombre,
                    telefono: telefono,
                    redireccion: redireccion,
                  });
                }}>
                Guardar
              </button>
            </div>
          </div>
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="bg-white rounded-lg shadow-lg p-6 max-w-sm w-full">
            <h2 className="text-lg font-semibold mb-4 text-gray-800">
              Confirmar actualización de PDF
            </h2>
            <p className="text-sm text-gray-600 mb-6">
              ¿Está seguro de que desea actualizar el PDF, se podría perder la
              firma?
            </p>

            <div className="flex justify-end gap-3">
              <button
                type="button"
                className="px-4 py-2 text-sm rounded-md border border-gray-300 text-gray-700 hover:bg-gray-100"
                onClick={cancelarCambioPDF}>
                Cancelar
              </button>
              <button
                type="button"
                className="px-4 py-2 text-sm rounded-md bg-blue-600 text-white hover:bg-blue-700"
                onClick={confirmarCambioPDF}>
                Confirmar
              </button>
            </div>
          </div>
        </div>
      )}

      {changeTarea && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-4 backdrop-blur-sm">
          <div className="max-h-[92vh] w-full max-w-5xl overflow-hidden rounded-2xl bg-white shadow-2xl ring-1 ring-slate-200">
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 bg-slate-50 px-6 py-5">
              <div className="min-w-0">
                <p className="text-xs font-black uppercase tracking-[0.18em] text-teal-700">
                  Editar tarea
                </p>
                <h2 className="mt-1 truncate text-2xl font-black text-slate-950">
                  {nombre}
                </h2>
                <p className="mt-1 text-sm font-semibold text-slate-500">
                  Actualiza la nota de llamada, el estado y la fecha programada.
                </p>
              </div>
              <button
                type="button"
                className="inline-flex h-10 w-10 flex-none cursor-pointer items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 shadow-sm transition hover:bg-slate-100 hover:text-slate-950"
                onClick={() => setChangeTarea(false)}>
                <FontAwesomeIcon icon={faXmark} />
              </button>
            </div>

            <form className="grid max-h-[calc(92vh-154px)] gap-5 overflow-y-auto p-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.8fr)]">
              <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <label
                  className="mb-3 flex items-center gap-2 text-sm font-black uppercase tracking-wide text-slate-700"
                  htmlFor="cliente">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                    <FontAwesomeIcon icon={faNoteSticky} />
                  </span>
                  Nota de llamada
                </label>
                <textarea
                  rows={16}
                  name="cliente"
                  id="cliente"
                  value={modCliente ?? ""}
                  onChange={(e) => {
                    setModCliente(e.target.value);
                    setNota(e.target.value);
                  }}
                  className="min-h-[320px] w-full resize-y rounded-xl border border-slate-300 bg-slate-50 p-4 text-sm leading-6 text-slate-900 outline-none transition focus:border-teal-500 focus:bg-white focus:ring-4 focus:ring-teal-100"
                  placeholder="Escribir nota de llamada..."
                />
              </section>

              <aside className="grid gap-4 content-start">
                <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                  <label
                    className="mb-3 flex items-center gap-2 text-sm font-black uppercase tracking-wide text-slate-700"
                    htmlFor="tarea">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                      <FontAwesomeIcon icon={faBriefcase} />
                    </span>
                    Tarea
                  </label>
                  <select
                    className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-bold text-slate-900 outline-none transition focus:border-teal-500 focus:ring-4 focus:ring-teal-100"
                    name="tarea"
                    id="tarea"
                    value={String(redireccion || selectTareaId)}
                    onChange={(e) => setRedireccion(e.target.value)}>
                    <option value={selectTareaId}>{selectTarea}</option>
                    {(allRows.tareas ?? []).map((e: any) => {
                      if (e[0] !== 0 && selectTarea != e[1]) {
                        return (
                          <option key={e[0]} value={e[0]}>
                            {e[1]}
                          </option>
                        );
                      }
                      return null;
                    })}
                  </select>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                  <label
                    className="mb-3 flex items-center gap-2 text-sm font-black uppercase tracking-wide text-slate-700"
                    htmlFor="fechatarea">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-amber-50 text-amber-700">
                      <FontAwesomeIcon icon={faCalendar} />
                    </span>
                    Fecha de tarea
                  </label>
                  <DatePicker
                    selected={selectedDate}
                    onChange={(date) => setSelectedDate(date)}
                    showTimeSelect
                    timeFormat="hh:mm aa"
                    timeIntervals={5}
                    dateFormat="dd/MM/yyyy hh:mm aa"
                    placeholderText="Elegir fecha y hora"
                    wrapperClassName="w-full"
                    className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-bold text-slate-900 outline-none transition focus:border-teal-500 focus:ring-4 focus:ring-teal-100"
                  />
                  <p className="mt-2 text-xs font-semibold text-slate-500">
                    Si no elegís fecha, se guarda la tarea sin programación.
                  </p>
                </section>

                <section className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-xs font-black uppercase tracking-wide text-slate-500">
                    Cliente
                  </p>
                  <p className="mt-1 break-words text-base font-black text-slate-900">
                    {nombre}
                  </p>
                  <p className="mt-2 text-sm font-semibold text-slate-600">
                    Teléfono: {telefono || "Sin teléfono"}
                  </p>
                </section>
              </aside>
            </form>

            <div className="flex flex-col-reverse gap-3 border-t border-slate-200 bg-white px-6 py-4 sm:flex-row sm:justify-end">
              <button
                type="button"
                className="inline-flex h-11 items-center justify-center rounded-xl border border-slate-300 bg-white px-5 text-sm font-black text-slate-700 transition hover:bg-slate-100"
                onClick={() => setChangeTarea(false)}>
                Cancelar
              </button>
              <button
                type="button"
                className="inline-flex h-11 items-center justify-center rounded-xl bg-teal-700 px-5 text-sm font-black text-white shadow-lg shadow-teal-700/20 transition hover:bg-teal-800"
                onClick={() => {
                  const dato =
                    modCliente && modCliente.trim() !== ""
                      ? modCliente
                      : (nota ?? "");
                  cambiarRegistro({
                    datonuevo: dato,
                    nota: nota,
                    idfecha: idfecha,
                    accion: formatLocalDateTime(selectedDate),
                    nombre: nombre,
                    telefono: telefono,
                    redireccion: redireccion,
                  });
                }}>
                Guardar cambios
              </button>
            </div>
          </div>
        </div>
      )}

      {motivoOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/55 p-4 backdrop-blur-sm">
          <div className="w-full max-w-xl overflow-hidden rounded-2xl bg-white shadow-2xl ring-1 ring-slate-200">
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 bg-slate-50 px-6 py-5">
              <div>
                <p className="text-xs font-black uppercase tracking-[0.18em] text-red-700">
                  No le interesa
                </p>
                <h2 className="mt-1 text-2xl font-black text-slate-950">
                  Seleccionar razón
                </h2>
                <p className="mt-1 text-sm font-semibold text-slate-500">
                  Elegí o administrá el motivo de desinterés del cliente.
                </p>
              </div>
              <button
                type="button"
                className="inline-flex h-10 w-10 flex-none cursor-pointer items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 shadow-sm transition hover:bg-slate-100 hover:text-slate-950"
                onClick={() => setMotivoOpen(false)}>
                <FontAwesomeIcon icon={faXmark} />
              </button>
            </div>

            <div className="grid gap-4 p-6">
              <label>
                <span className="mb-2 block text-xs font-black uppercase tracking-wide text-slate-600">
                  Razón de desinterés
                </span>
                <select
                  onChange={(e) => setMotivoSelect(e.target.value)}
                  className="h-11 w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-3 text-sm font-bold text-slate-900 outline-none transition focus:border-red-500 focus:ring-4 focus:ring-red-100"
                  defaultValue="">
                  <option value="" disabled>
                    Selecciona una opción...
                  </option>
                  {motivo.map((e, k) => (
                    <option key={k} value={e.razon}>
                      {e.razon}
                    </option>
                  ))}
                </select>
              </label>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-xl bg-emerald-50 px-4 text-sm font-black text-emerald-700 transition hover:bg-emerald-100"
                  onClick={() => addMotivo()}>
                  <FontAwesomeIcon icon={faPlus} />
                  Agregar razón
                </button>
                {motivSelect && (
                  <button
                    type="button"
                    className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-xl bg-red-50 px-4 text-sm font-black text-red-700 transition hover:bg-red-100"
                    onClick={() => deleteMotivo()}>
                    <FontAwesomeIcon icon={faTrash} />
                    Eliminar razón
                  </button>
                )}
              </div>
            </div>

            <div className="flex flex-col-reverse gap-3 border-t border-slate-200 bg-white px-6 py-4 sm:flex-row sm:justify-end">
              <button
                type="button"
                className="inline-flex h-11 cursor-pointer items-center justify-center rounded-xl border border-slate-300 bg-white px-5 text-sm font-black text-slate-700 transition hover:bg-slate-100"
                onClick={() => setMotivoOpen(false)}>
                Cancelar
              </button>
              <button
                type="button"
                onClick={() => {
                  cambiarRegistro({
                    datonuevo: motivSelect,
                    nota: nota,
                    idfecha: idfecha,
                    accion: accion,
                    nombre: nombre,
                    telefono: telefono,
                    redireccion: redireccion,
                  });
                  setMotivoOpen(false);
                }}
                className="inline-flex h-11 cursor-pointer items-center justify-center rounded-xl bg-red-700 px-5 text-sm font-black text-white shadow-lg shadow-red-700/20 transition hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-50"
                disabled={!motivSelect}>
                Guardar razón
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}


























