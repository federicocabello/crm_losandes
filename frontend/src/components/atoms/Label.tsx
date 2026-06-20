interface Props {
  name?: string;
  texto: string;
  id?: string;
}

export default function Label({ name, texto, id }: Props) {
  return (
    <label htmlFor={name} id={id} className="font-bold">
      {texto}
    </label>
  );
}
