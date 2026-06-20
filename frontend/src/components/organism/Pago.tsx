import { faMap } from "@fortawesome/free-solid-svg-icons";
import Icon from "../atoms/Icon";
import Label from "../atoms/Label";
import { useEffect, useState } from "react";
import TitleInput from "../atoms/TitleInput";
import type React from "react";

type Cuota = {
  monto: string;
  interes: string;
  vencimiento?: string;
  montoBase?: string;
};

interface Props {
  onChange: (
    e: React.ChangeEvent<
      HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement
    >,
  ) => void;
  restante: number;
  total: string;
  enganche: string;
  notaPago: string;
  fechaEmision: string;
  tipoPago: string;
  imagen: string | null;
  cuotas: Cuota[];
  idhoja: string;
  onCuotasChange: (cuotas: Cuota[]) => void;
  onImageChange: (image: File | null) => void;
  onDelete: () => void;
}

function addDaysToDate(dateStr: string, days: number): string {
  if (!dateStr) return "";
  const [y, m, d] = dateStr.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  date.setDate(date.getDate() + days);
  const yy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, "0");
  const dd = String(date.getDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

export default function Pago({
  onChange,
  restante,
  fechaEmision,
  cuotas,
  onCuotasChange,
  total,
  notaPago,
  tipoPago,
  enganche,
  imagen,
  onImageChange,
  onDelete,
}: Props) {
  const [tipopagoLocal, setTipopagoLocal] = useState("");
  const [numCuotas, setNumCuotas] = useState(0);

  const handleImageChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files ? event.target.files[0] : null;
    if (file) {
      onImageChange(file);
    }
  };

  useEffect(() => {
    setTipopagoLocal(tipoPago || "");

    if (cuotas && cuotas.length > 0) {
      setNumCuotas(cuotas.length);
    }
  }, [tipoPago, cuotas]);

  const handleChangeValCuotas = (value: string) => {
    const n = parseInt(value);
    setNumCuotas(n);

    if (!n || n <= 0) {
      onCuotasChange([]);
      return;
    }

    const montoPorCuota = restante > 0 ? restante / n : 0;

    const nuevas: Cuota[] = [];
    for (let i = 0; i < n; i++) {
      const existente = cuotas[i] || {
        monto: "",
        interes: "",
        vencimiento: "",
        montoBase: "",
      };

      nuevas.push({
        ...existente,
        monto: montoPorCuota.toFixed(2),
        montoBase: montoPorCuota.toFixed(2),
      });
    }
    onCuotasChange(nuevas);
  };

  const handleCuotaFieldChange = (
    index: number,
    field: keyof Cuota,
    value: string,
  ) => {
    const nuevas = cuotas.map((c, i) => {
      if (i !== index) return c;

      if (field === "monto") {
        return {
          ...c,
          monto: value,
          montoBase: value,
        };
      }

      if (field === "interes") {
        const interesNum = parseFloat(value) || 0;

        const baseStr = c.montoBase ?? c.monto;
        const baseNum = parseFloat(baseStr) || 0;

        if (!baseNum) {
          return {
            ...c,
            interes: value,
          };
        }

        const montoConInteres = baseNum + (baseNum * interesNum) / 100;

        return {
          ...c,
          interes: value,
          monto: montoConInteres.toFixed(2),
          montoBase: baseStr,
        };
      }

      return { ...c, [field]: value };
    });

    onCuotasChange(nuevas);
  };

  return (
    <>
      <p className="font-bold text-2xl text-center">Acuerdo de Pago</p>

      <div className="flex flex-col gap-5">
        <div className="flex justify-evenly">
          <div className="flex flex-col gap-5 w-1/2 p-3">
            <div className="flex flex-col gap-2">
              <Label name="total" texto="Precio Total" />
              <input
                className="border rounded-md p-2"
                type="number"
                name="total"
                id="total"
                onChange={onChange}
                defaultValue={total}
              />
            </div>

            <div className="flex flex-col gap-2">
              <Label name="enganche" texto="Enganche" />
              <input
                className="border rounded-md p-2"
                type="number"
                name="enganche"
                id="enganche"
                onChange={onChange}
                defaultValue={enganche}
              />
            </div>

            <div className="flex flex-col gap-2">
              <TitleInput>Saldo Restante</TitleInput>
              <p>{isNaN(restante) ? "0.00" : restante.toFixed(2)}</p>
            </div>
          </div>

          <div className="flex flex-col gap-5 w-1/2 p-3">
            <div className="flex flex-col gap-2">
              <Label name="tipopago" texto="Forma de Pago" />
              <select
                className="border rounded-md p-2"
                name="tipopago"
                id="tipopago"
                value={tipoPago || ""}
                onChange={(e) => {
                  setTipopagoLocal(e.target.value);
                  setNumCuotas(0);
                  onCuotasChange([]); // vaciamos cuotas
                  onChange(e); // guarda en form.tipopago
                }}>
                <option value="" disabled>
                  Forma de pago
                </option>
                <option value="totalidad">Todo (totalidad)</option>
                <option value="semanal">Semanal</option>
                <option value="mensual">Mensual</option>
              </select>
            </div>

            {tipopagoLocal === "totalidad" && (
              <div className="flex flex-col gap-2">
                <Label name="tipoPago" texto="Tipo de Pago" />
                <select
                  name="tipoPago"
                  className="border rounded-md p-2"
                  defaultValue=""
                  onChange={onChange}>
                  <option value="" disabled>
                    Seleccione...
                  </option>
                  <option value="EFECTIVO">Efectivo</option>
                  <option value="PAYPAL">PayPal</option>
                  <option value="CASH APP">Cash App</option>
                  <option value="CHEQUE">Cheque</option>
                  <option value="ZELLE">Zelle</option>
                  <option value="DEPÓSITO BANCARIO">Depósito Bancario</option>
                </select>
              </div>
            )}

            {(tipopagoLocal === "semanal" || tipopagoLocal === "mensual") && (
              <div className="flex flex-col gap-2">
                <Label name="cuotas" texto="Cantidad de cuotas" />
                <select
                  className="border rounded-md p-2"
                  name="cuotasLocal"
                  value={numCuotas || ""} // CONTROLADO
                  onChange={(e) => handleChangeValCuotas(e.target.value)}>
                  <option value="" disabled>
                    Cuotas..
                  </option>
                  <option value="1">1</option>
                  <option value="2">2</option>
                  <option value="3">3</option>
                  <option value="4">4</option>
                </select>
              </div>
            )}

            {numCuotas > 0 && (
              <table>
                <thead>
                  <tr>
                    <th>Valor Cuota</th>
                    <th>Porcentaje de interés (%)</th>
                    <th>Vencimiento</th>
                  </tr>
                </thead>
                <tbody>
                  {Array.from({ length: numCuotas }).map((_, i) => {
                    const cuota = cuotas[i] || {
                      monto: "",
                      interes: "",
                      vencimiento: "",
                    };

                    const fecha =
                      cuota.vencimiento && cuota.vencimiento !== ""
                        ? cuota.vencimiento
                        : addDaysToDate(fechaEmision, 10 * (i + 1));

                    return (
                      <tr key={i}>
                        <td>
                          <input
                            type="text"
                            className="border p-2 rounded-md my-2 "
                            placeholder={`Cuota ${i + 1}`}
                            value={cuota.monto}
                            onChange={(e) =>
                              handleCuotaFieldChange(i, "monto", e.target.value)
                            }
                          />
                        </td>
                        <td>
                          <input
                            type="text"
                            className="border p-2 rounded-md my-2 "
                            placeholder="%"
                            value={cuota.interes}
                            onChange={(e) =>
                              handleCuotaFieldChange(
                                i,
                                "interes",
                                e.target.value,
                              )
                            }
                          />
                        </td>
                        <td>
                          <input
                            type="date"
                            className="border p-2 rounded-md my-2"
                            value={fecha}
                            onChange={(e) =>
                              handleCuotaFieldChange(
                                i,
                                "vencimiento",
                                e.target.value,
                              )
                            }
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>

        <div className="flex justify-around">
          <div className="flex flex-col gap-5">
            <TitleInput>Notas de Pago</TitleInput>
            <textarea
              className="border rounded-md"
              name="notaspago"
              id="notaspago"
              defaultValue={notaPago}
              rows={10}
              cols={30}
              onChange={onChange}></textarea>
          </div>

          <div className="flex flex-col gap-5">
            <div className="flex gap-2">
              <Icon icon={faMap} />
              <TitleInput>Mapa</TitleInput>
            </div>

            {imagen == null || imagen == "" ? (
              <input
                type="file"
                name="mapa"
                id="mapa"
                onChange={handleImageChange}
                className="bg-orange-500/75 p-1 border rounded-md"
              />
            ) : (
              <>
                <img
                  src={`data:image/png;base64,${imagen}`}
                  className="w-30 h-30"
                />
                <p
                  onClick={onDelete}
                  className="bg-red-500 rounded-full text-white text-center w-5 h-auto">
                  X
                </p>
              </>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
