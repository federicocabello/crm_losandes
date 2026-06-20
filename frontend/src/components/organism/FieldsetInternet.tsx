import { faNetworkWired } from "@fortawesome/free-solid-svg-icons";
import InputRadio from "../atoms/InputRadio";
import Label from "../atoms/Label";
import Icon from "../atoms/Icon";
import TitleInput from "../atoms/TitleInput";
import type React from "react";

interface Props {
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function FieldsetInternet({ value, onChange }: Props) {
  return (
    <fieldset className="flex flex-col gap-5 text-center w-1/2">
      <div>
        <Icon icon={faNetworkWired} />
        <TitleInput>Internet</TitleInput>
      </div>
      <div className="flex gap-5 justify-around">
        <div className="flex flex-col">
          <InputRadio
            name="internetTipo"
            value="CCTV"
            id="cctv"
            checked={value === "CCTV"}
            onChange={onChange}
          />
          <Label name="cctv" texto="CCTV" />
        </div>
        <div className="flex flex-col">
          <InputRadio
            name="internetTipo"
            value="INTERNET"
            id="internet"
            checked={value === "INTERNET"}
            onChange={onChange}
          />
          <Label name="internet" texto="Internet" />
        </div>
      </div>
    </fieldset>
  );
}
