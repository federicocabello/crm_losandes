import type { ReactNode } from "react";

interface Props {
  children: ReactNode;
}

export default function Container({ children }: Props) {
  return (
    <section className="w-full">
      <div className="w-5/6 flex flex-col mx-auto gap-10 p-5">{children}</div>
    </section>
  );
}
