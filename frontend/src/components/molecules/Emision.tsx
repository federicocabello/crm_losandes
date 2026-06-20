import Icon from "../atoms/Icon";
import { faCalendar } from "@fortawesome/free-solid-svg-icons";
import Label from "../atoms/Label";
import InputDate from "../atoms/InputDate";

interface Props {
  info: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function Emision({ info, onChange }: Props) {
  return (
    <div className="flex flex-col gap-1">
      <div>
        <Icon icon={faCalendar} />
        <Label name="fechaEmision" texto="Fecha de emisión" />
      </div>
      <InputDate
        id="fechaEmision"
        name="fechaEmision"
        info={info}
        onChange={onChange}
      />
    </div>
  );
}
