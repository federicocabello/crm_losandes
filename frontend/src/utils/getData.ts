interface Props {
  empresa:string | null
  fechaData: string | null
}
  export default async function getData({fechaData,empresa}: Props) {
    const form = new FormData();
    form.append("eliminar", `${fechaData}`);
    form.append("empresa", `${empresa}`);

    try {
    const data = await fetch("/hoja_de_inspeccion", {
      method: "POST",
      body: form,
    });
    const datajson = await data.json();
    return datajson
    } catch (err) {
        return ({"Error":err})
    }
  }