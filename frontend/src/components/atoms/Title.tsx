interface Props {
  titulo: string;
  numero: string;
}

export default function Title({ titulo, numero }: Props) {
  return (
    <h1 className="text-2xl font-bold">
      {titulo} N°{numero}
    </h1>
  );
}
