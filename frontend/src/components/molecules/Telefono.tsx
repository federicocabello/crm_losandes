import Icon from "../atoms/Icon";
import { faPhone } from "@fortawesome/free-solid-svg-icons";
import Label from "../atoms/Label";
import Input from "../atoms/Input";

interface Props {
  info: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function Telefono({ info, onChange }: Props) {
  return (
    <div className="flex flex-col gap-1">
      <div>
        <Icon icon={faPhone} />
        <Label name="telefono" texto="Teléfono" />
      </div>
      <Input id="telefono" name="telefono" info={info} onChange={onChange} />
    </div>
  );
}
