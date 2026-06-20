interface Props {
  name: string;
  value: string;
  id: string;
  checked: boolean;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export default function InputRadio({
  name,
  value,
  id,
  checked,
  onChange,
}: Props) {
  return (
    <input
      type="radio"
      name={name}
      value={value}
      id={id}
      checked={checked}
      onChange={onChange}
    />
  );
}
