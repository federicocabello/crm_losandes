import type { ReactNode } from "react";

interface Props {
  children: ReactNode;
}

export default function TitleInput({ children }: Props) {
  return <p className="text-xl font-bold">{children}</p>;
}
