// src/components/organism/FieldsetServicio.tsx
import { faBriefcase } from "@fortawesome/free-solid-svg-icons";
import Icon from "../atoms/Icon";
import InputRadio from "../atoms/InputRadio";
import Label from "../atoms/Label";
import TitleInput from "../atoms/TitleInput";
import type React from "react";

interface Props {
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function FieldsetServicio({ value, onChange }: Props) {
  return (
    <fieldset className="flex flex-col gap-5 text-center w-1/2">
      <div>
        <Icon icon={faBriefcase} />
        <TitleInput>Servicio </TitleInput>
      </div>
      <div className="flex gap-5 justify-around">
        <div className="flex flex-col">
          <InputRadio
            id="mantPrev"
            name="servicio"
            value="MANTENIMIENTO PREVENTIVO"
            checked={value === "MANTENIMIENTO PREVENTIVO"}
            onChange={onChange}
          />
          <Label name="mantPrev" texto="Mantenimiento Preventivo" />
        </div>
        <div className="flex flex-col">
          <InputRadio
            id="instalacion"
            name="servicio"
            value="INSTALACIÓN"
            checked={value === "INSTALACIÓN"}
            onChange={onChange}
          />
          <Label id="instalacion" name="instalacion" texto="Instalación" />
        </div>
        <div className="flex flex-col">
          <InputRadio
            id="mantCorr"
            name="servicio"
            value="MANTENIMIENTO CORRECTIVO"
            checked={value === "MANTENIMIENTO CORRECTIVO"}
            onChange={onChange}
          />
          <Label
            id="mantCorr"
            name="mantCorr"
            texto="Mantenimiento Correctivo"
          />
        </div>

        <div className="flex flex-col">
          <InputRadio
            id="inspeccion"
            name="servicio"
            value="INSPECCIÓN"
            checked={value === "INSPECCIÓN"}
            onChange={onChange}
          />
          <Label id="inspeccion" name="inspeccion" texto="Inspección" />
        </div>
      </div>
    </fieldset>
  );
}
