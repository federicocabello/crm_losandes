import { useState } from "react";
import DatePicker, { registerLocale } from "react-datepicker";
import { es } from "date-fns/locale";
import "react-datepicker/dist/react-datepicker.css";

// Registrar idioma español
registerLocale("es", es);

export default function Calendario() {
  // Estado del calendario
  const [selectedDate, setSelectedDate] = useState<Date | null>(new Date());

  return (
    <div className="flex flex-col gap-2">
      <DatePicker
        selected={selectedDate}
        onChange={(date) => setSelectedDate(date)}
        showTimeSelect // Activa la selección de hora
        timeFormat="hh:mm aa" // Formato de 12 horas con AM/PM
        timeIntervals={5} // Intervalos de 5 minutos
        dateFormat="dd/MM/yyyy hh:mm aa" // Formato de fecha y hora con 12 horas
        locale="es" // Idioma español
        placeholderText="Elegir fecha y hora"
        className="border px-3 py-2 rounded-md w-64 focus:outline-none focus:ring-2 focus:ring-blue-400"
      />
    </div>
  );
}
