import Icon from "../atoms/Icon";
import { faLocationDot } from "@fortawesome/free-solid-svg-icons";
import Label from "../atoms/Label";
import Input from "../atoms/Input";

interface Props {
  info: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function Direccion({ info, onChange }: Props) {
  return (
    <div className="flex flex-col gap-1">
      <div>
        <Icon icon={faLocationDot} />
        <Label name="direccion" texto="Dirección" />
      </div>
      <Input id="direccion" name="direccion" info={info} onChange={onChange} />
    </div>
  );
}
