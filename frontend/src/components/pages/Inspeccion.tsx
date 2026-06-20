// Inspeccion.tsx
import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import Container from "../atoms/Container";
import Title from "../atoms/Title";
import Nombre from "../molecules/Nombre";
import Telefono from "../molecules/Telefono";
import Direccion from "../molecules/Direccion";
import Emision from "../molecules/Emision";
import formatToMMDDYYYY from "../../utils/formatFecha";
import getData from "../../utils/getData";
import FieldsetInternet from "../organism/FieldsetInternet";
import FieldsetServicio from "../organism/FieldsetServicio";
import Input from "../atoms/Input";
import TableMateriales, {
  type MaterialItem,
} from "../organism/TableMateriales";
import Pago from "../organism/Pago";

type Cuota = {
  monto: string;
  interes: string;
  vencimiento?: string;
};

type FormState = {
  idhoja: string; // datos[0]
  idfecha: string; // datos[1]
  fechaEmision: string; // datos[2]
  nombre: string; // datos[3]
  direccion: string; // datos[4]
  telefono: string; // datos[5]

  servicio: string; // datos[6]
  internetTipo: string; // parte de objeto (datos[7])

  notastecnicas: string; // notas (datos[8])

  total: string; // datos[9]
  enganche: string; // datos[10]
  tipopago: string; // datos[11]
  cuotas: Cuota[]; // para llenar datos[12..23]
  mapa: string;

  notaspago: string; // datos[24]
  empresa: string; // datos[25]
  tipoPago: string; // datos[26]

  materiales: MaterialItem[];
};

function addDaysToDate(dateStr: string, days: number): string {
  if (!dateStr) return "";
  // asumo formato YYYY-MM-DD
  const [y, m, d] = dateStr.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  date.setDate(date.getDate() + days);
  const yy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, "0");
  const dd = String(date.getDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

export default function Inspeccion() {
  const [form, setForm] = useState<FormState>({
    idhoja: "",
    idfecha: "",
    fechaEmision: "",
    nombre: "",
    direccion: "",
    telefono: "",

    servicio: "",
    internetTipo: "",

    notastecnicas: "",

    total: "",
    enganche: "",
    tipopago: "",
    cuotas: [],
    mapa: "",

    notaspago: "",
    empresa: "TS NETWORK",
    tipoPago: "",

    materiales: [{ cantidad: "", descripcion: "" }],
  });

  const [condicionalMapa, setCondicionalMapa] = useState("nuevo");
  const [accion, setAccion] = useState("");
  const fecha = sessionStorage.getItem("fecha");

  const [imagen, setImagen] = useState<File | null>(null);

  const handleImageChange = (newImage: File | null) => {
    setImagen(newImage);
  };

  const handleDeleteImage = () => {
    setImagen(null);
    setCondicionalMapa("eliminar");

    setAccion("actualizar");
    setForm((prevForm) => ({
      ...prevForm,
      mapa: "",
    }));
  };

  function toInputDateFormat(raw: any): string {
    if (!raw) return "";

    // Si ya viene en formato correcto, lo dejamos
    if (typeof raw === "string" && /^\d{4}-\d{2}-\d{2}$/.test(raw)) {
      return raw;
    }

    // Intentar parsear como Date
    const d = new Date(raw);
    if (isNaN(d.getTime())) {
      // último recurso: intentar cortar los primeros 10 caracteres
      // por si viene como "2024-04-29T00:00:00" o similar
      if (typeof raw === "string" && raw.length >= 10) {
        const s = raw.slice(0, 10);
        return /^\d{4}-\d{2}-\d{2}$/.test(s) ? s : "";
      }
      return "";
    }

    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  useEffect(() => {
    const fechaData = sessionStorage.getItem("fecha");
    const empresa = sessionStorage.getItem("empresa");

    const fetchData = async () => {
      setForm({
        idhoja: "",
        idfecha: "",
        fechaEmision: "",
        nombre: "",
        direccion: "",
        telefono: "",
        servicio: "",
        internetTipo: "",
        notastecnicas: "",
        total: "",
        enganche: "",
        tipopago: "",
        cuotas: [],
        mapa: "",
        notaspago: "",
        empresa: "",
        tipoPago: "",
        materiales: [{ cantidad: "", descripcion: "" }],
      });
      const datajson = await getData({ fechaData, empresa });

      const hoja = datajson.hoja;
      const mats = datajson.materiales || [];
      const fechaFormateada = formatToMMDDYYYY(hoja[0]);

      if (hoja[27] === null || hoja[27] === "") {
        setCondicionalMapa("nuevo");
        setAccion("actualizar");
      }

      if (hoja[27] !== "" && hoja[27] !== null) {
        setCondicionalMapa("nada");
      }

      const cuotas: { monto: string; interes: string; vencimiento: string }[] =
        [];

      for (let i = 0; i < 4; i++) {
        const baseIndex = 12 + i * 3;

        const monto = hoja[baseIndex];
        const interes = hoja[baseIndex + 1];
        const fechaVencimiento = hoja[baseIndex + 2];

        // Si la cuota no tiene monto, la saltamos (pero seguimos con las demás)
        if (monto === null || monto === undefined || monto === "") continue;

        const montoNum =
          typeof monto === "number" ? monto : parseFloat(String(monto));
        if (Number.isNaN(montoNum)) continue;

        cuotas.push({
          monto: montoNum.toFixed(2),
          interes: interes != null ? String(interes) : "",
          vencimiento: fechaVencimiento
            ? toInputDateFormat(fechaVencimiento)
            : "",
        });
      }

      const materiales: MaterialItem[] =
        mats.length > 0
          ? mats.map((m: any) => ({
              cantidad: m[0] != null ? String(m[0]) : "",
              descripcion: m[1] || "",
            }))
          : [{ cantidad: "", descripcion: "" }];

      const mapped: FormState = {
        idhoja: datajson.n_hoja[0],
        idfecha: fecha || "",
        fechaEmision: fechaFormateada,
        nombre: hoja[1] || "",
        direccion: hoja[2] || "",
        telefono: hoja[3] || "",

        servicio: hoja[4] || "",
        internetTipo: hoja[5],

        notastecnicas: hoja[6] || "",

        total: hoja[7] != null ? String(hoja[7]) : "",
        enganche: hoja[8] != null ? String(hoja[8]) : "",
        tipopago: hoja[11] || "",
        cuotas,

        notaspago: hoja[24],
        empresa: hoja[26] || "",
        tipoPago: "",
        mapa: hoja[27],

        materiales,
      };

      setForm(mapped);
    };

    fetchData();
  }, []);

  const handleChange = (
    e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>,
  ) => {
    const { name, value } = e.target;

    setForm((prev) => ({
      ...prev,
      [name]: value,
    }));
  };

  const handleMaterialesChange = (items: MaterialItem[]) => {
    setForm((prev) => ({
      ...prev,
      materiales: items,
    }));
  };

  const handleCuotasChange = (cuotas: Cuota[]) => {
    setForm((prev) => ({
      ...prev,
      cuotas,
    }));
  };

  const buildDatosArray = () => {
    //   const objeto =
    //     (form.internetTipo || "") +
    //     (form.objetoExtra ? ` - ${form.objetoExtra.toUpperCase()}` : "");

    const datos: any[] = [];

    datos[0] = form.idhoja;
    datos[1] = form.idfecha;
    datos[2] = form.fechaEmision;
    datos[3] = form.nombre;
    datos[4] = form.direccion;
    datos[5] = form.telefono;
    datos[6] = form.servicio;
    datos[7] = form.internetTipo;
    datos[8] = form.notastecnicas;
    datos[9] = form.total || "0";
    datos[10] = form.enganche || "0";
    datos[11] = form.tipopago || "";

    const totalNum = parseFloat(form.total || "0");
    const engNum = parseFloat(form.enganche || "0");
    const restante = totalNum - engNum;

    for (let i = 0; i < 4; i++) {
      const baseIndex = 12 + i * 3;
      const cuota = form.cuotas[i];

      if (cuota) {
        const interesStr = (cuota.interes || "").replace("%", "").trim();
        const interesNum = parseFloat(interesStr) || 0;

        let montoStr = cuota.monto;

        if (!montoStr && interesNum > 0 && restante > 0) {
          const montoCalc = (restante * interesNum) / 100;
          montoStr = montoCalc.toFixed(2);
        }

        if (montoStr) {
          const montoNum = parseFloat(montoStr.replace(",", "."));
          montoStr = isNaN(montoNum) ? "" : montoNum.toFixed(2);
        }

        datos[baseIndex] = montoStr || "";
        datos[baseIndex + 1] = cuota.interes || "";
        datos[baseIndex + 2] =
          cuota.vencimiento && cuota.vencimiento !== ""
            ? cuota.vencimiento
            : addDaysToDate(form.fechaEmision, 10 * (i + 1));
      } else {
        datos[baseIndex] = "";
        datos[baseIndex + 1] = "";
        datos[baseIndex + 2] = "";
      }
    }

    datos[24] = form.notaspago || "";
    datos[25] = form.empresa || "";
    datos[26] = form.tipoPago || "";

    return datos;
  };

  const buildMaterialesArray = () => {
    return form.materiales
      .filter((m) => m.cantidad !== "" || m.descripcion.trim() !== "")
      .map((m) => [m.cantidad || "0", m.descripcion.toUpperCase().trim()]);
  };

  const enviarForm = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    const datos = buildDatosArray();
    const materiales = buildMaterialesArray();

    const formElement = e.currentTarget;
    const fd = new FormData(formElement);

    if (imagen) {
      fd.append("mapa", imagen);
    }

    fd.set("datos", JSON.stringify(datos));
    fd.set("materiales", JSON.stringify(materiales));
    fd.set("accion", JSON.stringify(accion));
    fd.set("condicional_mapa", condicionalMapa);

    try {
      const res = await fetch("/hoja_de_inspeccion/guardar", {
        method: "POST",
        body: fd,
      });

      // aunque Flask haga redirect, fetch no cambia la URL del navegador
      if (res.ok) {
        if (res.redirected) {
          window.location.href = res.url;
        } else {
          window.location.href = "/registros";
        }
      } else {
        console.error("Error al guardar:", res.status);
        alert("Error al guardar la hoja (ver consola).");
      }
    } catch (err) {
      console.error("Error de red:", err);
      alert("Error de red al guardar.");
    }
  };

  const totalNum = parseFloat(form.total || "0");
  const engNum = parseFloat(form.enganche || "0");
  const restante = totalNum - engNum;

  return (
    <Container>
      <Title titulo="Hoja de inspección" numero={form.idhoja} />

      <form
        onSubmit={enviarForm}
        encType="multipart/form-data" // importante para que FormData incluya el archivo
      >
        <div className="flex flex-col gap-10">
          <div className="flex justify-between">
            <Emision info={form.fechaEmision} onChange={handleChange} />
            <Nombre info={form.nombre} onChange={handleChange} />
            <Telefono info={form.telefono} onChange={handleChange} />
            <Direccion info={form.direccion} onChange={handleChange} />
          </div>

          <div className="flex justify-around">
            <FieldsetServicio value={form.servicio} onChange={handleChange} />
            <FieldsetInternet
              value={form.internetTipo}
              onChange={handleChange}
            />
          </div>
          {/* 
          <div className="flex flex-col">
            <TitleInput>Otro:</TitleInput>
            <Input
              id="objetoExtra"
              name="objetoExtra"
              info={form.objetoExtra}
              onChange={handleChange}
            />
          </div> */}

          <TableMateriales
            items={form.materiales}
            onChange={handleMaterialesChange}
          />

          <p className="font-bold text-2xl text-center">Notas Técnicas</p>
          <Input
            id="notastecnicas"
            info={form.notastecnicas}
            onChange={handleChange}
            name="notastecnicas"
          />

          <Pago
            idhoja={form.idhoja}
            onChange={handleChange}
            restante={restante}
            fechaEmision={form.fechaEmision}
            cuotas={form.cuotas}
            total={form.total}
            tipoPago={form.tipopago}
            enganche={form.enganche}
            notaPago={form.notaspago}
            onCuotasChange={handleCuotasChange}
            imagen={form.mapa}
            onImageChange={handleImageChange}
            onDelete={handleDeleteImage}
          />

          <div className="m-auto">
            <button
              type="submit"
              className="p-2 bg-blue-500 rounded-md text-white">
              Guardar
            </button>
          </div>
        </div>
      </form>
    </Container>
  );
}
