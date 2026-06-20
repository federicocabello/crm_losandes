import Icon from "../atoms/Icon";
import { faCircleUser } from "@fortawesome/free-solid-svg-icons";
import Label from "../atoms/Label";
import Input from "../atoms/Input";

interface Props {
  info: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function Nombre({ info, onChange }: Props) {
  return (
    <div className="flex flex-col gap-1">
      <div>
        <Icon icon={faCircleUser} />
        <Label name="nombre" texto="Nombre del Cliente" />
      </div>
      <Input id="nombre" name="nombre" info={info} onChange={onChange} />
    </div>
  );
}
