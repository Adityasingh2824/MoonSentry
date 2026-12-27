import { notFound, redirect } from "next/navigation";
import { cookies } from "next/headers";
import Console from "../Console";

export const metadata = {title: "Assessment console | MoonSentry", robots: {index:false, follow:false}};
export const dynamic = "force-dynamic";

export default async function Page({params, searchParams}: PageProps<"/console/[[...view]]">) {
  if (process.env.NODE_ENV !== "development" || process.env.APP_ENV !== "local" ||
      !process.env.CONSOLE_GATEWAY) notFound();
  const {view} = await params;
  const query = await searchParams;
  const area = view?.join("/") || "overview";
  if (!["sign-in","overview","comparisons","review","reports"].includes(area)) notFound();
  if (area !== "sign-in" && !(await cookies()).has("moon_local_session")) redirect("/console/sign-in");
  const run = typeof query.run === "string" && /^run_[a-f0-9]+$/.test(query.run) ? query.run : "";
  return <Console key={area + run} area={area} runId={run}/>;
}
