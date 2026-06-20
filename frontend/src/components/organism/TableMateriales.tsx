import { faTrashCan } from "@fortawesome/free-solid-svg-icons";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import TitleInput from "../atoms/TitleInput";

export type MaterialItem = {
  cantidad: string;
  descripcion: string;
};

interface Props {
  items: MaterialItem[];
  onChange: (items: MaterialItem[]) => void;
}

export default function TableMateriales({ items, onChange }: Props) {
  const addItem = () => {
    onChange([...items, { cantidad: "", descripcion: "" }]);
  };

  const removeItem = (index: number) => {
    onChange(items.filter((_, i) => i !== index));
  };

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement>,
    index: number
  ) => {
    const { name, value } = e.target;
    const updated = items.map((item, i) =>
      i === index ? { ...item, [name]: value } : item
    );
    onChange(updated);
  };

  return (
    <div className="flex flex-col gap-2">
      <TitleInput>Materiales</TitleInput>
      <table className="border w-full">
        <thead>
          <tr className="border bg-blue-800 text-white">
            <th className="w-1/6 p-2">Cantidad</th>
            <th className="w-5/6 p-2">Descripción</th>
            <th className="w-1/6 p-2"></th>
          </tr>
        </thead>

        <tbody>
          {items.map((item, index) => (
            <tr key={index} className="border">
              <td className="p-3">
                <input
                  type="number"
                  name="cantidad"
                  value={item.cantidad}
                  onChange={(e) => handleChange(e, index)}
                  className="border rounded-md p-1 w-full"
                />
              </td>

              <td className="p-3">
                <input
                  type="text"
                  name="descripcion"
                  value={item.descripcion}
                  onChange={(e) => handleChange(e, index)}
                  className="border rounded-md p-1 w-full"
                />
              </td>

              <td className="text-center">
                <button
                  type="button"
                  onClick={() => removeItem(index)}
                  className="bg-orange-400 p-2 rounded-full text-white">
                  <FontAwesomeIcon icon={faTrashCan} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <button
        type="button"
        className="font-bold p-2 bg-green-500 text-white rounded-md w-1/6"
        onClick={addItem}>
        Agregar Item
      </button>
    </div>
  );
}
