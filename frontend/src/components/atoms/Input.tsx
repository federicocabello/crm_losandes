interface Props {
  id: string;
  name: string;
  info: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function Input({ id, name, info, onChange }: Props) {
  return (
    <input
      onChange={onChange}
      type="text"
      id={id}
      name={name}
      value={info}
      className="p-1 uppercase border rounded rouded-md "
    />
  );
}
